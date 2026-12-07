import json

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from accounts.models import LEVELS
from core.services import award, skill_progress
from learning.models import Question, Quiz, QuizAttempt
from . import ai
from .gemini import GeminiError, is_configured
from .models import ChatMessage, ChatSession, LearningPlan
from .utils import ai_limited


@login_required
def home(request):
    sessions = ChatSession.objects.filter(user=request.user, mode="tutor")[:15]
    return render(request, "tutor/home.html", {"sessions": sessions, "configured": is_configured()})


@login_required
def conversation(request):
    sessions = ChatSession.objects.filter(user=request.user, mode="conversation")[:10]
    return render(request, "tutor/conversation.html", {"scenarios": ai.SCENARIOS, "sessions": sessions})


@login_required
@require_POST
def new_chat(request):
    mode = "conversation" if request.POST.get("mode") == "conversation" else "tutor"
    scenario = request.POST.get("scenario", "")
    if mode == "conversation":
        if scenario not in ai.SCENARIOS:
            return redirect("tutor:conversation")
        title, _, opener = ai.SCENARIOS[scenario]
        s = ChatSession.objects.create(user=request.user, mode=mode, scenario=scenario, title=title)
        ChatMessage.objects.create(session=s, role="model", content=opener)
    else:
        s = ChatSession.objects.create(user=request.user, mode="tutor", title="New chat")
        ChatMessage.objects.create(session=s, role="model", content="Hi! I'm Spark ✨ your English tutor. Ask me about grammar, vocabulary, pronunciation, or paste a sentence and I'll check it.")
    return redirect("tutor:chat", pk=s.pk)


@login_required
def chat(request, pk):
    s = get_object_or_404(ChatSession, pk=pk, user=request.user)
    return render(request, "tutor/chat.html", {"s": s, "msgs": s.messages.all(), "configured": is_configured()})


@login_required
@require_POST
def send(request, pk):
    s = get_object_or_404(ChatSession, pk=pk, user=request.user)
    try:
        text = str(json.loads(request.body or "{}").get("message", "")).strip()
    except ValueError:
        return JsonResponse({"error": "Invalid request."}, status=400)
    if not text:
        return JsonResponse({"error": "Type a message first."}, status=400)
    if len(text) > 1500:
        return JsonResponse({"error": "Message too long (max 1500 characters)."}, status=400)
    if ai_limited(request.user):
        return JsonResponse({"error": "You reached the hourly AI limit. Try again later."}, status=429)
    history = [(m.role, m.content) for m in s.messages.all()]
    try:
        reply = ai.chat_reply(s, history, text)
    except GeminiError as e:
        return JsonResponse({"error": str(e)}, status=502)
    ChatMessage.objects.create(session=s, role="user", content=text)
    ChatMessage.objects.create(session=s, role="model", content=reply)
    if s.title == "New chat":
        s.title = text[:60]
    s.save()
    award(request.user, "chat", 3, f"Chat: {s.title}", f"chat:{s.id}:{s.messages.count()}")
    return JsonResponse({"reply": reply})


@login_required
@require_POST
def delete_chat(request, pk):
    s = get_object_or_404(ChatSession, pk=pk, user=request.user)
    mode = s.mode
    s.delete()
    return redirect("tutor:conversation" if mode == "conversation" else "tutor:home")


@login_required
def writing_assistant(request):
    return render(request, "tutor/writing_assistant.html", {"configured": is_configured()})


@login_required
@require_POST
def writing_api(request):
    try:
        data = json.loads(request.body or "{}")
    except ValueError:
        return JsonResponse({"error": "Invalid request."}, status=400)
    text, task = str(data.get("text", "")).strip(), data.get("task", "feedback")
    if len(text.split()) < 3:
        return JsonResponse({"error": "Write at least 3 words first."}, status=400)
    if len(text) > 4000:
        return JsonResponse({"error": "Text too long (max 4000 characters)."}, status=400)
    if task not in ("feedback", "proofread", "formal", "casual", "simplify", "expand"):
        return JsonResponse({"error": "Unknown task."}, status=400)
    if ai_limited(request.user):
        return JsonResponse({"error": "You reached the hourly AI limit. Try again later."}, status=429)
    try:
        fb = ai.writing_feedback(text, request.user.profile.level, task)
    except GeminiError as e:
        return JsonResponse({"error": str(e)}, status=502)
    award(request.user, "writing", 5, "AI writing assistant", f"assist:{task}")
    return JsonResponse({"feedback": fb})


@login_required
def quiz_generator(request):
    mine = Quiz.objects.filter(owner=request.user)[:10]
    if request.method == "POST":
        topic = request.POST.get("topic", "").strip()[:120]
        level = request.POST.get("level", request.user.profile.level)
        kind = request.POST.get("kind", "grammar")
        try:
            count = max(3, min(10, int(request.POST.get("count", 5))))
        except ValueError:
            count = 5
        if len(topic) < 3 or level not in dict(LEVELS) or kind not in ("grammar", "vocabulary", "reading"):
            messages.error(request, "Enter a topic (at least 3 characters) and valid options.")
        elif ai_limited(request.user):
            messages.error(request, "You reached the hourly AI limit. Try again later.")
        else:
            try:
                data = ai.generate_quiz(topic, level, count, kind)
            except GeminiError as e:
                messages.error(request, str(e))
            else:
                quiz = Quiz.objects.create(title=data["title"], kind="ai", level=level, owner=request.user)
                for i, q in enumerate(data["questions"]):
                    o = q["options"]
                    Question.objects.create(quiz=quiz, text=q["text"], option_a=o[0], option_b=o[1], option_c=o[2],
                                            option_d=o[3], correct=q["answer"], explanation=q["explanation"], order=i)
                award(request.user, "quizgen", 5, f"Generated quiz: {quiz.title}", f"quizgen:{quiz.id}")
                return redirect("learning:quiz", pk=quiz.pk)
    return render(request, "tutor/quiz_generator.html", {"levels": LEVELS, "mine": mine, "configured": is_configured()})


@login_required
def plan(request):
    p = request.user.profile
    if request.method == "POST":
        goal = request.POST.get("goal", "").strip()[:200]
        try:
            hours, weeks = int(request.POST.get("hours", 3)), int(request.POST.get("weeks", 4))
        except ValueError:
            hours, weeks = 3, 4
        hours, weeks = max(1, min(40, hours)), max(1, min(8, weeks))
        focus = ", ".join(request.POST.getlist("focus"))[:200]
        if len(goal) < 5:
            messages.error(request, "Describe your goal (at least 5 characters).")
        elif ai_limited(request.user):
            messages.error(request, "You reached the hourly AI limit. Try again later.")
        else:
            skills = ", ".join(f"{s['name']} {s['pct']}%" for s in skill_progress(request.user))
            weak = QuizAttempt.objects.filter(user=request.user)[:5]
            ctx = (f"Level {p.level}, main goal type {p.get_goal_display()}, streak {p.streak} days, XP {p.xp}. "
                   f"Skill progress: {skills}. Recent quiz scores: {[a.percent for a in weak]}")
            try:
                data = ai.generate_plan(ctx, goal, hours, weeks, focus)
            except GeminiError as e:
                messages.error(request, str(e))
            else:
                LearningPlan.objects.create(user=request.user, goal=goal, hours_per_week=hours, data=json.dumps(data))
                award(request.user, "plan", 10, "Created a learning plan", "plan")
                messages.success(request, "Your personalized plan is ready!")
                return redirect("tutor:plan")
    latest = LearningPlan.objects.filter(user=request.user).first()
    data, done = None, []
    if latest:
        data, done = json.loads(latest.data), json.loads(latest.done or "[]")
        total = 0
        for wi, w in enumerate(data["weeks"]):
            w["tasks"] = [{"text": t, "key": f"{wi}-{ti}", "done": f"{wi}-{ti}" in done} for ti, t in enumerate(w["tasks"])]
            total += len(w["tasks"])
        pct = int(100 * len(done) / total) if total else 0
    else:
        pct = 0
    return render(request, "tutor/plan.html", {"plan": latest, "data": data, "pct": pct, "configured": is_configured(),
                                               "focus_options": ["Reading", "Vocabulary", "Grammar", "Listening", "Writing", "Speaking"]})


@login_required
@require_POST
def plan_toggle(request):
    latest = LearningPlan.objects.filter(user=request.user).first()
    key = request.POST.get("key", "")
    if not latest or not key.replace("-", "").isdigit():
        return JsonResponse({"error": "Not found"}, status=404)
    done = json.loads(latest.done or "[]")
    state = key not in done
    done = done + [key] if state else [k for k in done if k != key]
    latest.done = json.dumps(done)
    latest.save(update_fields=["done"])
    if state:
        award(request.user, "plan_task", 3, "Completed a plan task", f"plantask:{latest.id}:{key}")
    return JsonResponse({"done": state, "count": len(done)})

import json
from datetime import timedelta

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.cache import cache
from django.db.models import Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_GET, require_POST

from accounts.models import LEVELS
from core.models import Activity, Bookmark
from core.services import award, done_count
from tutor import ai
from tutor.gemini import GeminiError
from tutor.utils import ai_limited
from .models import *  # noqa


def _bookmarked(user, kind):
    return set(Bookmark.objects.filter(user=user, kind=kind).values_list("obj_id", flat=True))


def _level_filter(request, qs):
    lvl = request.GET.get("level", "")
    if lvl in dict(LEVELS):
        qs = qs.filter(level=lvl)
    return qs, lvl


# ---------- Reading ----------
@login_required
def reading(request):
    qs, lvl = _level_filter(request, Article.objects.all())
    q = request.GET.get("q", "").strip()[:60]
    if q:
        qs = qs.filter(Q(title__icontains=q) | Q(summary__icontains=q) | Q(category__icontains=q))
    read = set(Activity.objects.filter(user=request.user, kind="read", ref__startswith="article:").values_list("ref", flat=True))
    return render(request, "learning/reading.html", {"articles": qs, "levels": LEVELS, "lvl": lvl, "q": q,
                                                     "read": read, "saved": _bookmarked(request.user, "article")})


@login_required
def article(request, slug):
    a = get_object_or_404(Article, slug=slug)
    return render(request, "learning/article.html", {
        "a": a, "quizzes": a.quizzes.all(), "saved": a.pk in _bookmarked(request.user, "article"),
        "is_read": Activity.objects.filter(user=request.user, kind="read", ref=f"article:{a.pk}").exists()})


@login_required
@require_POST
def article_complete(request, slug):
    a = get_object_or_404(Article, slug=slug)
    done = Activity.objects.filter(user=request.user, kind="read", ref=f"article:{a.pk}").exists()
    award(request.user, "read", 0 if done else 10, f"Read “{a.title}”", f"article:{a.pk}")
    messages.success(request, "Already marked as read." if done else "Nice reading! +10 XP")
    return redirect("learning:article", slug=slug)


# ---------- Vocabulary ----------
@login_required
def vocab(request):
    qs = VocabWord.objects.filter(created_by=None)
    qs, lvl = _level_filter(request, qs)
    q = request.GET.get("q", "").strip()[:60]
    if q:
        qs = qs.filter(Q(word__icontains=q) | Q(definition__icontains=q))
    mine = set(UserWord.objects.filter(user=request.user).values_list("word_id", flat=True))
    deck = UserWord.objects.filter(user=request.user).select_related("word")
    due = deck.filter(next_review__lte=timezone.localdate()).count()
    return render(request, "learning/vocab.html", {"words": qs, "levels": LEVELS, "lvl": lvl, "q": q, "mine": mine,
                                                   "deck": deck, "due": due})


@login_required
@require_POST
def vocab_add(request):
    w = get_object_or_404(VocabWord, pk=request.POST.get("id") or 0)
    if w.created_by_id not in (None, request.user.id):
        return JsonResponse({"error": "Not allowed"}, status=403)
    obj, created = UserWord.objects.get_or_create(user=request.user, word=w)
    if created:
        award(request.user, "vocab_add", 2, f"Saved “{w.word}”")
    return JsonResponse({"added": created})


@login_required
@require_POST
def vocab_custom(request):
    word = request.POST.get("word", "").strip()[:60]
    definition = request.POST.get("definition", "").strip()[:250]
    if not word or not definition:
        return JsonResponse({"error": "Word and meaning are required."}, status=400)
    w = VocabWord.objects.create(word=word, definition=definition, example=request.POST.get("example", "").strip()[:250],
                                 level=request.user.profile.level, topic="My words", created_by=request.user)
    UserWord.objects.get_or_create(user=request.user, word=w)
    award(request.user, "vocab_add", 3, f"Added “{word}”")
    return JsonResponse({"added": True})


@login_required
def vocab_review(request):
    due = list(UserWord.objects.filter(user=request.user, next_review__lte=timezone.localdate())
               .select_related("word").order_by("box", "id")[:15])
    cards = [{"id": d.id, "word": d.word.word, "pos": d.word.part_of_speech, "definition": d.word.definition,
              "example": d.word.example} for d in due]
    return render(request, "learning/vocab_review.html", {"cards": cards, "deck_size": UserWord.objects.filter(user=request.user).count()})


@login_required
@require_POST
def vocab_grade(request):
    uw = get_object_or_404(UserWord, pk=request.POST.get("id") or 0, user=request.user)
    grade = request.POST.get("grade")
    if grade not in ("again", "good", "easy"):
        return JsonResponse({"error": "Bad grade"}, status=400)
    if grade == "again":
        uw.box, uw.wrong = 0, uw.wrong + 1
    else:
        uw.box = min(5, uw.box + (2 if grade == "easy" else 1))
        uw.correct += 1
    uw.next_review = timezone.localdate() + timedelta(days=UserWord.INTERVALS[uw.box])
    uw.save()
    return JsonResponse({"box": uw.box, "next": uw.next_review.isoformat()})


@login_required
@require_GET
def vocab_lookup(request):
    w = request.GET.get("w", "").strip().lower()[:40]
    if not w.isalpha():
        return JsonResponse({"found": False})
    obj = VocabWord.objects.filter(word__iexact=w).filter(Q(created_by=None) | Q(created_by=request.user)).first()
    if obj:
        return JsonResponse({"found": True, "id": obj.id, "word": obj.word, "definition": obj.definition,
                             "example": obj.example, "saved": UserWord.objects.filter(user=request.user, word=obj).exists()})
    cached = cache.get(f"def:{w}")
    if cached:
        return JsonResponse(cached)
    if ai_limited(request.user):
        return JsonResponse({"found": False, "note": "AI limit reached for this hour."})
    try:
        d = ai.define_word(w, request.user.profile.level)
    except GeminiError as e:
        return JsonResponse({"found": False, "note": str(e)})
    data = {"found": True, "id": None, "word": w, "definition": d["definition"], "example": d.get("example", ""),
            "saved": False, "ai": True}
    cache.set(f"def:{w}", data, 3600)
    return JsonResponse(data)


# ---------- Grammar & quizzes ----------
@login_required
def grammar(request):
    qs, lvl = _level_filter(request, GrammarLesson.objects.all())
    return render(request, "learning/grammar.html", {"lessons": qs, "levels": LEVELS, "lvl": lvl,
                                                     "saved": _bookmarked(request.user, "grammar")})


@login_required
def lesson(request, slug):
    l = get_object_or_404(GrammarLesson, slug=slug)
    return render(request, "learning/lesson.html", {"l": l, "quizzes": l.quizzes.filter(owner=None),
                                                    "saved": l.pk in _bookmarked(request.user, "grammar")})


@login_required
def quizzes(request):
    qs = Quiz.objects.filter(owner=None).exclude(kind="ai")
    mine = Quiz.objects.filter(owner=request.user)
    best = {}
    for a in QuizAttempt.objects.filter(user=request.user):
        best[a.quiz_id] = max(best.get(a.quiz_id, 0), a.percent)
    return render(request, "learning/quizzes.html", {"quizzes": qs, "mine": mine, "best": best})


def _quiz_for(user, pk):
    q = get_object_or_404(Quiz.objects.prefetch_related("questions"), pk=pk)
    if q.owner_id and q.owner_id != user.id:
        from django.http import Http404
        raise Http404
    return q


@login_required
def quiz_take(request, pk):
    quiz = _quiz_for(request.user, pk)
    questions = list(quiz.questions.all())
    if request.method == "POST":
        answers, score = {}, 0
        for q in questions:
            a = request.POST.get(f"q{q.id}", "")
            answers[str(q.id)] = a if a in "ABCD" else ""
            score += answers[str(q.id)] == q.correct and bool(a)
        if not any(answers.values()):
            messages.error(request, "Please answer at least one question.")
            return render(request, "learning/quiz.html", {"quiz": quiz, "questions": questions})
        att = QuizAttempt.objects.create(user=request.user, quiz=quiz, score=score, total=len(questions),
                                         answers=json.dumps(answers))
        xp = score * 5 + (10 if score == len(questions) else 0)
        award(request.user, quiz.activity_kind, xp, f"Quiz: {quiz.title} ({score}/{len(questions)})", f"quiz:{quiz.id}")
        return redirect("learning:quiz_result", pk=quiz.pk, attempt_id=att.pk)
    return render(request, "learning/quiz.html", {"quiz": quiz, "questions": questions})


@login_required
def quiz_result(request, pk, attempt_id):
    att = get_object_or_404(QuizAttempt, pk=attempt_id, quiz_id=pk, user=request.user)
    amap = att.answer_map
    rows = [{"q": q, "chosen": amap.get(str(q.id), ""), "ok": amap.get(str(q.id)) == q.correct}
            for q in att.quiz.questions.all()]
    return render(request, "learning/quiz_result.html", {"att": att, "rows": rows, "quiz": att.quiz})


# ---------- Listening ----------
@login_required
def listening(request):
    qs, lvl = _level_filter(request, ListeningExercise.objects.all())
    return render(request, "learning/listening.html", {"items": qs, "levels": LEVELS, "lvl": lvl})


@login_required
def listen(request, slug):
    x = get_object_or_404(ListeningExercise, slug=slug)
    return render(request, "learning/listen.html", {"x": x, "quizzes": x.quizzes.all(),
                                                    "saved": x.pk in _bookmarked(request.user, "listening")})


# ---------- Writing ----------
@login_required
def writing(request):
    qs, lvl = _level_filter(request, WritingPrompt.objects.all())
    subs = WritingSubmission.objects.filter(user=request.user).select_related("prompt")[:8]
    return render(request, "learning/writing.html", {"prompts": qs, "levels": LEVELS, "lvl": lvl, "subs": subs})


@login_required
def writing_practice(request, pk=None):
    prompt = get_object_or_404(WritingPrompt, pk=pk) if pk else None
    return render(request, "learning/writing_practice.html", {"prompt": prompt})


@login_required
@require_POST
def writing_submit(request):
    try:
        data = json.loads(request.body or "{}")
    except ValueError:
        return JsonResponse({"error": "Invalid request."}, status=400)
    text = str(data.get("text", "")).strip()
    if len(text.split()) < 5:
        return JsonResponse({"error": "Write at least 5 words first."}, status=400)
    if len(text) > 5000:
        return JsonResponse({"error": "Please keep it under 5000 characters."}, status=400)
    if ai_limited(request.user):
        return JsonResponse({"error": "You reached the hourly AI limit. Try again later."}, status=429)
    prompt = WritingPrompt.objects.filter(pk=data.get("prompt_id") or 0).first()
    try:
        fb = ai.writing_feedback(text, request.user.profile.level, "feedback", prompt.prompt if prompt else "")
    except GeminiError as e:
        return JsonResponse({"error": str(e)}, status=502)
    sub = WritingSubmission.objects.create(user=request.user, prompt=prompt, text=text, score=fb.get("score"),
                                           feedback=json.dumps(fb))
    award(request.user, "writing", 15, f"Writing: {prompt.title if prompt else 'Free writing'}", f"writing:{sub.id}")
    return JsonResponse({"feedback": fb})


# ---------- Speaking ----------
@login_required
def speaking(request):
    qs, lvl = _level_filter(request, SpeakingPrompt.objects.all())
    return render(request, "learning/speaking.html", {"prompts": qs, "levels": LEVELS, "lvl": lvl,
                                                      "attempts": SpeakingAttempt.objects.filter(user=request.user).select_related("prompt")[:6]})


@login_required
def speaking_practice(request, pk):
    return render(request, "learning/speaking_practice.html", {"p": get_object_or_404(SpeakingPrompt, pk=pk)})


@login_required
@require_POST
def speaking_submit(request, pk):
    p = get_object_or_404(SpeakingPrompt, pk=pk)
    try:
        data = json.loads(request.body or "{}")
    except ValueError:
        return JsonResponse({"error": "Invalid request."}, status=400)
    text = str(data.get("transcript", "")).strip()
    if len(text.split()) < 5:
        return JsonResponse({"error": "Say or type at least 5 words first."}, status=400)
    if len(text) > 4000:
        return JsonResponse({"error": "Transcript too long."}, status=400)
    if ai_limited(request.user):
        return JsonResponse({"error": "You reached the hourly AI limit. Try again later."}, status=429)
    try:
        fb = ai.speaking_feedback(text, p.prompt, request.user.profile.level)
    except GeminiError as e:
        return JsonResponse({"error": str(e)}, status=502)
    a = SpeakingAttempt.objects.create(user=request.user, prompt=p, transcript=text, score=fb.get("score"), feedback=json.dumps(fb))
    award(request.user, "speaking", 15, f"Speaking: {p.title}", f"speaking:{a.id}")
    return JsonResponse({"feedback": fb})

from datetime import timedelta

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Count, Q, Sum
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from .models import Activity, Bookmark, Notification, UserAchievement
from .services import ACHIEVEMENTS, skill_progress, today_xp


def error_404(request, exception=None):
    return render(request, "core/error.html", {"code": 404, "text": "We couldn't find that page."}, status=404)


def error_500(request):
    return render(request, "core/error.html", {"code": 500, "text": "Something went wrong on our side."}, status=500)


def _daily_xp(user, days):
    today = timezone.localdate()
    rows = dict(Activity.objects.filter(user=user, day__gt=today - timedelta(days=days))
                .values_list("day").annotate(t=Sum("xp")))
    return [(today - timedelta(days=i), rows.get(today - timedelta(days=i), 0)) for i in range(days - 1, -1, -1)]


@login_required
def dashboard(request):
    from learning.models import UserWord
    from tutor.models import LearningPlan
    p = request.user.profile
    tx = today_xp(request.user)
    week = _daily_xp(request.user, 7)
    due = UserWord.objects.filter(user=request.user, next_review__lte=timezone.localdate()).count()
    skills = skill_progress(request.user)
    weakest = min(skills, key=lambda s: s["pct"])
    ctx = {
        "today_xp": tx, "goal_pct": min(100, int(100 * tx / p.daily_goal_xp)) if p.daily_goal_xp else 0,
        "week": week, "week_total": sum(x for _, x in week), "week_max": max([x for _, x in week] + [1]),
        "skills": skills, "weakest": weakest, "due_words": due,
        "recent": Activity.objects.filter(user=request.user)[:6],
        "badges": UserAchievement.objects.filter(user=request.user).count(),
        "plan": LearningPlan.objects.filter(user=request.user).first(),
    }
    return render(request, "core/dashboard.html", ctx)


@login_required
def progress(request):
    from learning.models import QuizAttempt
    days = _daily_xp(request.user, 14)
    by_kind = Activity.objects.filter(user=request.user).values("kind").annotate(n=Count("id"), xp=Sum("xp")).order_by("-xp")
    return render(request, "core/progress.html", {
        "days": days, "max": max([x for _, x in days] + [1]), "by_kind": by_kind, "skills": skill_progress(request.user),
        "attempts": QuizAttempt.objects.filter(user=request.user).select_related("quiz")[:10],
        "total_minutes": Activity.objects.filter(user=request.user).count() * 5,
    })


@login_required
def achievements(request):
    earned = {a.code: a.earned for a in UserAchievement.objects.filter(user=request.user)}
    items = [{"name": n, "desc": d, "icon": i, "earned": earned.get(c)} for c, n, d, i, _ in ACHIEVEMENTS]
    return render(request, "core/achievements.html", {"items": items, "count": len(earned), "total": len(items)})


@login_required
def notifications(request):
    items = list(Notification.objects.filter(user=request.user)[:50])
    return render(request, "core/notifications.html", {"items": items})


@login_required
@require_POST
def notifications_read_all(request):
    Notification.objects.filter(user=request.user, read=False).update(read=True)
    return redirect("core:notifications")


def resolve_bookmark(kind, obj_id):
    """Returns (title, url) for a bookmarkable object or None."""
    from community.models import Post
    from learning.models import Article, GrammarLesson, ListeningExercise
    try:
        if kind == "article":
            o = Article.objects.get(pk=obj_id); return o.title, reverse("learning:article", args=[o.slug])
        if kind == "grammar":
            o = GrammarLesson.objects.get(pk=obj_id); return o.title, reverse("learning:lesson", args=[o.slug])
        if kind == "listening":
            o = ListeningExercise.objects.get(pk=obj_id); return o.title, reverse("learning:listen", args=[o.slug])
        if kind == "post":
            o = Post.objects.get(pk=obj_id, hidden=False); return o.title, reverse("community:post", args=[o.pk])
    except Exception:
        return None
    return None


@login_required
@require_POST
def bookmark_toggle(request):
    kind, raw = request.POST.get("kind", ""), request.POST.get("id", "")
    if not raw.isdigit():
        return JsonResponse({"error": "Bad request"}, status=400)
    existing = Bookmark.objects.filter(user=request.user, kind=kind, obj_id=int(raw))
    if existing.exists():
        existing.delete()
        return JsonResponse({"saved": False})
    found = resolve_bookmark(kind, int(raw))
    if not found:
        return JsonResponse({"error": "Not found"}, status=404)
    Bookmark.objects.create(user=request.user, kind=kind, obj_id=int(raw), title=found[0][:200], url=found[1])
    return JsonResponse({"saved": True})


@login_required
def bookmarks(request):
    return render(request, "core/bookmarks.html", {"items": Bookmark.objects.filter(user=request.user)})


@login_required
def search(request):
    from learning.models import Article, GrammarLesson, VocabWord
    q = request.GET.get("q", "").strip()[:60]
    res = {}
    if len(q) >= 2:
        res["articles"] = Article.objects.filter(Q(title__icontains=q) | Q(summary__icontains=q))[:8]
        res["lessons"] = GrammarLesson.objects.filter(Q(title__icontains=q) | Q(summary__icontains=q))[:8]
        res["words"] = VocabWord.objects.filter(Q(word__icontains=q) | Q(definition__icontains=q), created_by=None)[:10]
    return render(request, "core/search.html", {"q": q, "res": res})

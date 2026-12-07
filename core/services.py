from datetime import timedelta
from django.db.models import Count, Sum
from django.utils import timezone

from .models import Activity, Notification, UserAchievement

ACHIEVEMENTS = [
    ("first_steps", "First Steps", "Complete your first activity", "🚀", lambda s: s["activities"] >= 1),
    ("streak_3", "On a Roll", "Reach a 3-day streak", "🔥", lambda s: s["streak"] >= 3),
    ("streak_7", "Week Warrior", "Reach a 7-day streak", "⚡", lambda s: s["streak"] >= 7),
    ("xp_100", "Century", "Earn 100 XP", "💯", lambda s: s["xp"] >= 100),
    ("xp_500", "Rising Star", "Earn 500 XP", "⭐", lambda s: s["xp"] >= 500),
    ("reader", "Bookworm", "Read 5 articles", "📚", lambda s: s["read_articles"] >= 5),
    ("word_collector", "Word Collector", "Save 20 words to your deck", "🗂️", lambda s: s["words"] >= 20),
    ("flash_fan", "Flashcard Fan", "Review flashcards 3 times", "🃏", lambda s: s.get("vocab", 0) >= 3),
    ("quiz_ace", "Quiz Ace", "Score 100% on a quiz", "🎯", lambda s: s["perfect"] >= 1),
    ("quiz_master", "Quiz Master", "Finish 10 quizzes", "🏆", lambda s: s["quizzes"] >= 10),
    ("listener", "Sharp Ears", "Complete 3 listening exercises", "🎧", lambda s: s.get("listening", 0) >= 3),
    ("writer", "Budding Writer", "Submit 3 writing pieces", "✍️", lambda s: s.get("writing", 0) >= 3),
    ("speaker", "Confident Speaker", "Finish 3 speaking practices", "🎤", lambda s: s.get("speaking", 0) >= 3),
    ("chatter", "AI Conversationalist", "Send 10 AI chat messages", "💬", lambda s: s.get("chat", 0) >= 10),
    ("planner", "Planner", "Create a learning plan", "🗺️", lambda s: s.get("plan", 0) >= 1),
    ("spark_member", "Spark Member", "Share a post in SparkSpace", "✨", lambda s: s.get("community", 0) >= 1),
]
ACH_BY_CODE = {a[0]: a for a in ACHIEVEMENTS}


def today_xp(user):
    return Activity.objects.filter(user=user, day=timezone.localdate()).aggregate(t=Sum("xp"))["t"] or 0


def notify(user, message, url=""):
    Notification.objects.create(user=user, message=message[:250], url=url)


def user_stats(user):
    from learning.models import QuizAttempt, UserWord
    s = dict(Activity.objects.filter(user=user).values_list("kind").annotate(c=Count("id")))
    p = user.profile
    attempts = QuizAttempt.objects.filter(user=user)
    s.update(
        activities=sum(s.values()), streak=p.streak, xp=p.xp, words=UserWord.objects.filter(user=user).count(),
        quizzes=attempts.count(), perfect=sum(1 for a in attempts if a.total and a.score == a.total),
        read_articles=done_count(user, "read", "article:"),
    )
    return s


def check_achievements(user):
    stats = user_stats(user)
    have = set(UserAchievement.objects.filter(user=user).values_list("code", flat=True))
    new = []
    for code, name, desc, icon, rule in ACHIEVEMENTS:
        if code not in have and rule(stats):
            UserAchievement.objects.get_or_create(user=user, code=code)
            notify(user, f"{icon} Achievement unlocked: {name}!", "/achievements/")
            new.append(name)
    return new


def award(user, kind, xp, note="", ref=""):
    """Record activity, give XP, update streak, daily-goal + achievement notifications. Returns new achievement names."""
    profile = user.profile
    today = timezone.localdate()
    if ref and Activity.objects.filter(user=user, ref=ref, day=today).exists():
        xp = 0  # no farming the same item twice in a day
    before = today_xp(user)
    Activity.objects.create(user=user, kind=kind, xp=xp, note=note[:200], ref=ref[:60], day=today)
    if profile.last_active != today:
        profile.streak = profile.streak + 1 if profile.last_active == today - timedelta(days=1) else 1
        profile.last_active = today
        profile.longest_streak = max(profile.longest_streak, profile.streak)
        if profile.notify_streak and profile.streak > 1:
            notify(user, f"🔥 {profile.streak}-day streak! Keep it going.", "/")
    profile.xp += xp
    profile.save()
    if before < profile.daily_goal_xp <= before + xp:
        notify(user, "🎯 Daily goal reached. Great work today!", "/")
    return check_achievements(user)


def done_count(user, kind, prefix=""):
    qs = Activity.objects.filter(user=user, kind=kind)
    qs = qs.filter(ref__startswith=prefix) if prefix else qs.exclude(ref="")
    return qs.values("ref").distinct().count()


def skill_progress(user):
    from learning.models import Article, ListeningExercise, Quiz, UserWord

    def pct(a, b):
        return min(100, int(100 * a / b)) if b else 0

    return [
        {"name": "Reading", "url": "learning:reading", "icon": "📖", "cls": "c1", "desc": "Articles & comprehension",
         "pct": pct(done_count(user, "read", "article:"), Article.objects.count())},
        {"name": "Vocabulary", "url": "learning:vocab", "icon": "🗂️", "cls": "c2", "desc": "Words & flashcards",
         "pct": pct(UserWord.objects.filter(user=user).count(), 50)},
        {"name": "Grammar", "url": "learning:grammar", "icon": "🧩", "cls": "c3", "desc": "Lessons & quizzes",
         "pct": pct(done_count(user, "grammar"), Quiz.objects.filter(kind="grammar", owner=None).count())},
        {"name": "Listening", "url": "learning:listening", "icon": "🎧", "cls": "c4", "desc": "Hear it, understand it",
         "pct": pct(done_count(user, "listening"), ListeningExercise.objects.count())},
        {"name": "Writing", "url": "learning:writing", "icon": "✍️", "cls": "c5", "desc": "Practice with AI feedback",
         "pct": pct(done_count(user, "writing"), 5)},
        {"name": "Speaking", "url": "learning:speaking", "icon": "🎤", "cls": "c6", "desc": "Say it out loud",
         "pct": pct(done_count(user, "speaking"), 5)},
    ]

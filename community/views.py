from datetime import timedelta

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db.models import Count, Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from core.models import Bookmark
from core.services import award, notify
from .filters import check_text, needs_support
from .models import CATEGORIES, REACTIONS, Comment, Post, Reaction, Report


def is_mod(user):
    return user.is_authenticated and (user.is_staff or user.groups.filter(name="Moderators").exists())


def _reaction_data(user, qs_field, objs):
    """Return {obj_id: {kind: count}} and the set of (obj_id, kind) the user reacted with."""
    ids = [o.id for o in objs]
    counts, mine = {}, set()
    for r in Reaction.objects.filter(**{f"{qs_field}__in": ids}):
        oid = getattr(r, f"{qs_field}_id")
        counts.setdefault(oid, {}).setdefault(r.kind, 0)
        counts[oid][r.kind] += 1
        if r.user_id == user.id:
            mine.add((oid, r.kind))
    return counts, mine


def _decorate(user, objs, field):
    counts, mine = _reaction_data(user, field, objs)
    for o in objs:
        o.rx = [{"kind": k, "emoji": e, "n": counts.get(o.id, {}).get(k, 0), "on": (o.id, k) in mine} for k, e in REACTIONS]
    return objs


@login_required
def feed(request):
    cat = request.GET.get("cat", "")
    sort = request.GET.get("sort", "new")
    qs = Post.objects.filter(hidden=False).annotate(ncomments=Count("comments", filter=Q(comments__hidden=False), distinct=True),
                                                    nreact=Count("reactions", distinct=True))
    if cat in dict(CATEGORIES):
        qs = qs.filter(category=cat)
    qs = qs.order_by("-nreact", "-created") if sort == "top" else qs.order_by("-created")
    posts = _decorate(request.user, list(qs[:40]), "post")
    saved = set(Bookmark.objects.filter(user=request.user, kind="post").values_list("obj_id", flat=True))
    return render(request, "community/feed.html", {"posts": posts, "cats": CATEGORIES, "cat": cat, "sort": sort,
                                                   "saved": saved, "mod": is_mod(request.user)})


@login_required
def new_post(request):
    if request.method == "POST":
        title, body = request.POST.get("title", "").strip(), request.POST.get("body", "").strip()
        cat = request.POST.get("category", "random")
        err = None
        if not 3 <= len(title) <= 120:
            err = "Title must be 3–120 characters."
        elif not 10 <= len(body) <= 3000:
            err = "Post must be 10–3000 characters."
        elif cat not in dict(CATEGORIES):
            err = "Choose a category."
        elif Post.objects.filter(author=request.user, created__gte=timezone.now() - timedelta(hours=1)).count() >= 10:
            err = "You're posting a lot! Please wait a bit."
        else:
            err = check_text(title + " " + body)
        if err:
            messages.error(request, err)
            return render(request, "community/new.html", {"cats": CATEGORIES, "title": title, "body": body, "cat": cat})
        post = Post.objects.create(author=request.user, alias=request.user.profile.alias, title=title, body=body, category=cat)
        award(request.user, "community", 5, "Shared in SparkSpace", f"post:{post.id}")
        if needs_support(title + " " + body):
            messages.info(request, "💛 We care about you. If you feel unsafe or in crisis, please contact local emergency services or a trusted person right now.")
        messages.success(request, "Posted anonymously as " + post.alias)
        return redirect("community:post", pk=post.pk)
    return render(request, "community/new.html", {"cats": CATEGORIES, "cat": request.GET.get("cat", "random")})


@login_required
def post_detail(request, pk):
    mod = is_mod(request.user)
    post = get_object_or_404(Post, pk=pk)
    if post.hidden and not mod:
        raise PermissionDenied
    comments = list(post.comments.filter(hidden=False) if not mod else post.comments.all())
    _decorate(request.user, comments, "comment")
    _decorate(request.user, [post], "post")
    tops = [c for c in comments if c.parent_id is None]
    for c in tops:
        c.kids = [r for r in comments if r.parent_id == c.id]
    saved = Bookmark.objects.filter(user=request.user, kind="post", obj_id=post.pk).exists()
    return render(request, "community/post.html", {"post": post, "tops": tops, "mod": mod, "saved": saved,
                                                   "reasons": Report._meta.get_field("reason").choices,
                                                   "mine_post": post.author_id == request.user.id})


@login_required
@require_POST
def add_comment(request, pk):
    post = get_object_or_404(Post, pk=pk, hidden=False)
    body = request.POST.get("body", "").strip()
    parent = None
    if request.POST.get("parent"):
        parent = get_object_or_404(Comment, pk=request.POST["parent"], post=post, hidden=False)
        parent = parent.parent or parent  # replies are one level deep
    err = None
    if not 2 <= len(body) <= 1500:
        err = "Comment must be 2–1500 characters."
    elif Comment.objects.filter(author=request.user, created__gte=timezone.now() - timedelta(minutes=10)).count() >= 20:
        err = "Slow down a little and try again in a few minutes."
    else:
        err = check_text(body)
    if err:
        messages.error(request, err)
        return redirect("community:post", pk=pk)
    c = Comment.objects.create(post=post, parent=parent, author=request.user, alias=request.user.profile.alias, body=body)
    award(request.user, "community", 2, "Commented in SparkSpace", f"comment:{c.id}")
    target = parent.author if parent else post.author
    if target.id != request.user.id and target.profile.notify_community:
        notify(target, "💬 Someone replied to " + ("your comment" if parent else f"your post “{post.title[:40]}”"), f"/spark/post/{post.id}/")
    messages.success(request, "Comment added.")
    return redirect("community:post", pk=pk)


@login_required
@require_POST
def delete_post(request, pk):
    post = get_object_or_404(Post, pk=pk)
    if post.author_id != request.user.id and not is_mod(request.user):
        raise PermissionDenied
    post.delete()
    messages.success(request, "Post deleted.")
    return redirect("community:feed")


@login_required
@require_POST
def delete_comment(request, pk):
    c = get_object_or_404(Comment, pk=pk)
    if c.author_id != request.user.id and not is_mod(request.user):
        raise PermissionDenied
    post_id = c.post_id
    c.delete()
    messages.success(request, "Comment deleted.")
    return redirect("community:post", pk=post_id)


@login_required
@require_POST
def react(request):
    kind, target, raw = request.POST.get("kind"), request.POST.get("target"), request.POST.get("id", "")
    if kind not in dict(REACTIONS) or target not in ("post", "comment") or not raw.isdigit():
        return JsonResponse({"error": "Bad request"}, status=400)
    model = Post if target == "post" else Comment
    obj = get_object_or_404(model, pk=int(raw), hidden=False)
    lookup = {"user": request.user, target: obj, "kind": kind}
    existing = Reaction.objects.filter(**lookup)
    if existing.exists():
        existing.delete()
        on = False
    else:
        Reaction.objects.create(**lookup)
        on = True
    return JsonResponse({"on": on, "count": Reaction.objects.filter(**{target: obj, "kind": kind}).count()})


@login_required
@require_POST
def report(request):
    target, raw, reason = request.POST.get("target"), request.POST.get("id", ""), request.POST.get("reason")
    if target not in ("post", "comment") or not raw.isdigit() or reason not in dict(Report._meta.get_field("reason").choices):
        messages.error(request, "Invalid report.")
        return redirect("community:feed")
    obj = get_object_or_404(Post if target == "post" else Comment, pk=int(raw))
    if obj.author_id == request.user.id:
        messages.error(request, "You can't report your own content.")
    elif Report.objects.filter(reporter=request.user, status="open", **{target: obj}).exists():
        messages.info(request, "You already reported this. Moderators will review it.")
    else:
        Report.objects.create(reporter=request.user, reason=reason, details=request.POST.get("details", "")[:300], **{target: obj})
        if Report.objects.filter(status="open", **{target: obj}).values("reporter").distinct().count() >= 3:
            obj.hidden = True  # auto-hide pending review
            obj.save(update_fields=["hidden"])
        messages.success(request, "Thanks. Our moderators will review this report.")
    pid = obj.pk if target == "post" else obj.post_id
    return redirect("community:post", pk=pid) if not (obj.hidden and not is_mod(request.user)) else redirect("community:feed")


@login_required
def moderation(request):
    if not is_mod(request.user):
        raise PermissionDenied
    status = request.GET.get("status", "open")
    reports = Report.objects.filter(status=status if status in ("open", "removed", "dismissed") else "open").select_related("post", "comment", "comment__post")
    return render(request, "community/moderation.html", {"reports": reports, "status": status})


@login_required
@require_POST
def moderate(request, pk, action):
    if not is_mod(request.user):
        raise PermissionDenied
    r = get_object_or_404(Report, pk=pk)
    obj = r.post or r.comment
    if action == "remove" and obj:
        obj.hidden = True
        obj.save(update_fields=["hidden"])
        Report.objects.filter(status="open", **({"post": r.post} if r.post else {"comment": r.comment})).update(status="removed")
        notify(obj.author, "Your SparkSpace content was removed for breaking community guidelines.")
    elif action == "dismiss":
        r.status = "dismissed"; r.save()
        if obj and obj.hidden:
            obj.hidden = False; obj.save(update_fields=["hidden"])  # restore auto-hidden content
    else:
        messages.error(request, "Unknown action.")
    return redirect("community:moderation")

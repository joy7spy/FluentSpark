def globals(request):
    if not request.user.is_authenticated:
        return {}
    from .models import Notification
    return {"unread_count": Notification.objects.filter(user=request.user, read=False).count(),
            "me": request.user.profile}

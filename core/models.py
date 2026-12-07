from django.conf import settings
from django.db import models
from django.utils import timezone


class Activity(models.Model):
    """Every XP-earning action. `day` is stored separately so reports never depend on MySQL time-zone tables."""
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="activities")
    kind = models.CharField(max_length=20)
    xp = models.PositiveIntegerField(default=0)
    note = models.CharField(max_length=200, blank=True)
    ref = models.CharField(max_length=60, blank=True)
    day = models.DateField(default=timezone.localdate, db_index=True)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created"]
        verbose_name_plural = "activities"


class UserAchievement(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="achievements")
    code = models.CharField(max_length=40)
    earned = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("user", "code")


class Notification(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifications")
    message = models.CharField(max_length=250)
    url = models.CharField(max_length=200, blank=True)
    read = models.BooleanField(default=False)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created"]


class Bookmark(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="bookmarks")
    kind = models.CharField(max_length=20)
    obj_id = models.PositiveIntegerField()
    title = models.CharField(max_length=200)
    url = models.CharField(max_length=200)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("user", "kind", "obj_id")
        ordering = ["-created"]

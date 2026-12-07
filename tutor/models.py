from django.conf import settings
from django.db import models


class ChatSession(models.Model):
    MODES = [("tutor", "AI Tutor"), ("conversation", "Conversation practice")]
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="chats")
    mode = models.CharField(max_length=12, choices=MODES, default="tutor")
    scenario = models.CharField(max_length=20, blank=True)
    title = models.CharField(max_length=80, default="New chat")
    created = models.DateTimeField(auto_now_add=True)
    updated = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated"]


class ChatMessage(models.Model):
    session = models.ForeignKey(ChatSession, on_delete=models.CASCADE, related_name="messages")
    role = models.CharField(max_length=5, choices=[("user", "user"), ("model", "model")])
    content = models.TextField()
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]


class LearningPlan(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="plans")
    goal = models.CharField(max_length=200)
    hours_per_week = models.PositiveSmallIntegerField(default=3)
    data = models.TextField()
    done = models.TextField(default="[]")
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created"]

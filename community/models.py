from django.conf import settings
from django.db import models

CATEGORIES = [("wins", "🎉 Small wins"), ("help", "🙋 Need help"), ("tips", "💡 Study tips"),
              ("motivation", "🔥 Motivation"), ("grammar", "🧩 Grammar talk"), ("random", "🎈 Just chatting")]
REACTIONS = [("heart", "❤️"), ("hug", "🤗"), ("spark", "✨"), ("clap", "👏")]


class Post(models.Model):
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="spark_posts")
    alias = models.CharField(max_length=40)
    title = models.CharField(max_length=120)
    body = models.TextField(max_length=3000)
    category = models.CharField(max_length=12, choices=CATEGORIES, default="random")
    hidden = models.BooleanField(default=False)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created"]


class Comment(models.Model):
    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name="comments")
    parent = models.ForeignKey("self", null=True, blank=True, on_delete=models.CASCADE, related_name="replies")
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="spark_comments")
    alias = models.CharField(max_length=40)
    body = models.TextField(max_length=1500)
    hidden = models.BooleanField(default=False)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created"]


class Reaction(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="spark_reactions")
    post = models.ForeignKey(Post, null=True, blank=True, on_delete=models.CASCADE, related_name="reactions")
    comment = models.ForeignKey(Comment, null=True, blank=True, on_delete=models.CASCADE, related_name="reactions")
    kind = models.CharField(max_length=6, choices=REACTIONS)

    class Meta:
        unique_together = [("user", "post", "kind"), ("user", "comment", "kind")]


class Report(models.Model):
    STATUS = [("open", "Open"), ("removed", "Content removed"), ("dismissed", "Dismissed")]
    reporter = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="spark_reports")
    post = models.ForeignKey(Post, null=True, blank=True, on_delete=models.CASCADE, related_name="reports")
    comment = models.ForeignKey(Comment, null=True, blank=True, on_delete=models.CASCADE, related_name="reports")
    reason = models.CharField(max_length=20, choices=[("harassment", "Harassment or bullying"), ("hate", "Hate speech"),
                                                      ("selfharm", "Self-harm concern"), ("spam", "Spam"),
                                                      ("personal", "Shares personal info"), ("other", "Other")])
    details = models.CharField(max_length=300, blank=True)
    status = models.CharField(max_length=10, choices=STATUS, default="open")
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created"]

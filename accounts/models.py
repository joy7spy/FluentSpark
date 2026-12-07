import random
from django.conf import settings
from django.db import models
from django.db.models.signals import post_save
from django.dispatch import receiver

LEVELS = [("A1", "A1 Beginner"), ("A2", "A2 Elementary"), ("B1", "B1 Intermediate"),
          ("B2", "B2 Upper-Intermediate"), ("C1", "C1 Advanced")]
GOALS = [("general", "General English"), ("work", "Career & Business"), ("study", "Academic / IELTS"),
         ("travel", "Travel"), ("speaking", "Speaking confidence")]
ADJ = ["Bright", "Calm", "Brave", "Kind", "Quiet", "Sunny", "Gentle", "Curious", "Happy", "Swift", "Cosy", "Lucky"]
NOUN = ["Fox", "Owl", "Panda", "Otter", "Falcon", "Maple", "River", "Comet", "Lotus", "Robin", "Willow", "Koala"]


def make_alias():
    return f"{random.choice(ADJ)}{random.choice(NOUN)}{random.randint(10, 99)}"


class Profile(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="profile")
    display_name = models.CharField(max_length=60, blank=True)
    level = models.CharField(max_length=2, choices=LEVELS, default="A2")
    goal = models.CharField(max_length=20, choices=GOALS, default="general")
    daily_goal_xp = models.PositiveIntegerField(default=30)
    bio = models.CharField(max_length=200, blank=True)
    xp = models.PositiveIntegerField(default=0)
    streak = models.PositiveIntegerField(default=0)
    longest_streak = models.PositiveIntegerField(default=0)
    last_active = models.DateField(null=True, blank=True)
    alias = models.CharField(max_length=40, default=make_alias)
    theme = models.CharField(max_length=5, choices=[("light", "Light"), ("dark", "Dark")], default="light")
    notify_streak = models.BooleanField(default=True)
    notify_community = models.BooleanField(default=True)
    created = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Profile({self.user.username})"

    @property
    def name(self):
        return self.display_name or self.user.username

    @property
    def rank(self):
        return self.xp // 100 + 1


@receiver(post_save, sender=settings.AUTH_USER_MODEL)
def create_profile(sender, instance, created, **kwargs):
    if created:
        Profile.objects.get_or_create(user=instance)

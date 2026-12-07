import json
from django.conf import settings
from django.db import models
from django.utils import timezone
from accounts.models import LEVELS


class Article(models.Model):
    title = models.CharField(max_length=160)
    slug = models.SlugField(unique=True)
    level = models.CharField(max_length=2, choices=LEVELS)
    category = models.CharField(max_length=40)
    summary = models.CharField(max_length=250)
    body = models.TextField()
    read_minutes = models.PositiveSmallIntegerField(default=2)

    class Meta:
        ordering = ["level", "title"]

    def __str__(self):
        return self.title


class VocabWord(models.Model):
    word = models.CharField(max_length=60)
    part_of_speech = models.CharField(max_length=20, blank=True)
    definition = models.CharField(max_length=250)
    example = models.CharField(max_length=250, blank=True)
    level = models.CharField(max_length=2, choices=LEVELS, default="B1")
    topic = models.CharField(max_length=40, blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.CASCADE,
                                   related_name="custom_words")

    class Meta:
        ordering = ["word"]

    def __str__(self):
        return self.word


class UserWord(models.Model):
    INTERVALS = [0, 1, 2, 4, 8, 16]  # Leitner boxes -> days until next review
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="deck")
    word = models.ForeignKey(VocabWord, on_delete=models.CASCADE)
    box = models.PositiveSmallIntegerField(default=0)
    next_review = models.DateField(default=timezone.localdate)
    correct = models.PositiveIntegerField(default=0)
    wrong = models.PositiveIntegerField(default=0)

    class Meta:
        unique_together = ("user", "word")


class GrammarLesson(models.Model):
    title = models.CharField(max_length=160)
    slug = models.SlugField(unique=True)
    level = models.CharField(max_length=2, choices=LEVELS)
    summary = models.CharField(max_length=250)
    content = models.TextField()
    order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["order", "title"]

    def __str__(self):
        return self.title


class ListeningExercise(models.Model):
    title = models.CharField(max_length=160)
    slug = models.SlugField(unique=True)
    level = models.CharField(max_length=2, choices=LEVELS)
    transcript = models.TextField()
    description = models.CharField(max_length=250, blank=True)

    class Meta:
        ordering = ["level", "title"]

    def __str__(self):
        return self.title


class Quiz(models.Model):
    KINDS = [("grammar", "Grammar"), ("reading", "Reading"), ("listening", "Listening"), ("ai", "AI generated")]
    title = models.CharField(max_length=160)
    kind = models.CharField(max_length=10, choices=KINDS, default="grammar")
    level = models.CharField(max_length=2, choices=LEVELS, default="B1")
    lesson = models.ForeignKey(GrammarLesson, null=True, blank=True, on_delete=models.CASCADE, related_name="quizzes")
    article = models.ForeignKey(Article, null=True, blank=True, on_delete=models.CASCADE, related_name="quizzes")
    listening = models.ForeignKey(ListeningExercise, null=True, blank=True, on_delete=models.CASCADE, related_name="quizzes")
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.CASCADE, related_name="ai_quizzes")
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["kind", "level", "title"]
        verbose_name_plural = "quizzes"

    def __str__(self):
        return self.title

    @property
    def activity_kind(self):
        return {"grammar": "grammar", "reading": "read", "listening": "listening"}.get(self.kind, "quiz")


class Question(models.Model):
    quiz = models.ForeignKey(Quiz, on_delete=models.CASCADE, related_name="questions")
    text = models.CharField(max_length=300)
    option_a = models.CharField(max_length=200)
    option_b = models.CharField(max_length=200)
    option_c = models.CharField(max_length=200)
    option_d = models.CharField(max_length=200)
    correct = models.CharField(max_length=1, choices=[(c, c) for c in "ABCD"])
    explanation = models.CharField(max_length=300, blank=True)
    order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["order", "id"]

    @property
    def options(self):
        return [("A", self.option_a), ("B", self.option_b), ("C", self.option_c), ("D", self.option_d)]


class QuizAttempt(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="attempts")
    quiz = models.ForeignKey(Quiz, on_delete=models.CASCADE, related_name="attempts")
    score = models.PositiveSmallIntegerField()
    total = models.PositiveSmallIntegerField()
    answers = models.TextField(default="{}")
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created"]

    @property
    def percent(self):
        return int(100 * self.score / self.total) if self.total else 0

    @property
    def answer_map(self):
        try:
            return json.loads(self.answers)
        except ValueError:
            return {}


class WritingPrompt(models.Model):
    title = models.CharField(max_length=120)
    prompt = models.TextField()
    level = models.CharField(max_length=2, choices=LEVELS)
    min_words = models.PositiveSmallIntegerField(default=60)

    class Meta:
        ordering = ["level", "title"]

    def __str__(self):
        return self.title


class WritingSubmission(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="writings")
    prompt = models.ForeignKey(WritingPrompt, null=True, blank=True, on_delete=models.SET_NULL)
    text = models.TextField()
    score = models.PositiveSmallIntegerField(null=True, blank=True)
    feedback = models.TextField(blank=True)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created"]


class SpeakingPrompt(models.Model):
    title = models.CharField(max_length=120)
    prompt = models.TextField()
    tips = models.CharField(max_length=250, blank=True)
    level = models.CharField(max_length=2, choices=LEVELS)

    class Meta:
        ordering = ["level", "title"]

    def __str__(self):
        return self.title


class SpeakingAttempt(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="speakings")
    prompt = models.ForeignKey(SpeakingPrompt, on_delete=models.CASCADE)
    transcript = models.TextField()
    score = models.PositiveSmallIntegerField(null=True, blank=True)
    feedback = models.TextField(blank=True)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created"]

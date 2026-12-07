from django.core.management.base import BaseCommand
from django.db import transaction

from learning import seed_data as d
from learning.models import (Article, GrammarLesson, ListeningExercise, Question, Quiz, SpeakingPrompt,
                             VocabWord, WritingPrompt)


def make_quiz(title, kind, level, rows, **links):
    quiz, created = Quiz.objects.get_or_create(title=title, kind=kind, owner=None, defaults={"level": level, **links})
    if created:
        for i, (t, a, b, c, dd, correct, exp) in enumerate(rows):
            Question.objects.create(quiz=quiz, text=t, option_a=a, option_b=b, option_c=c, option_d=dd,
                                    correct=correct, explanation=exp, order=i)
    return created


class Command(BaseCommand):
    help = "Loads realistic sample learning content (safe to run many times)."

    @transaction.atomic
    def handle(self, *args, **opts):
        for title, slug, level, cat, summ, body, mins in d.ARTICLES:
            Article.objects.update_or_create(slug=slug, defaults=dict(title=title, level=level, category=cat, summary=summ, body=body, read_minutes=mins))
        seen = set()
        for w, pos, df, ex, lv, topic in d.WORDS:
            if w in seen:
                continue
            seen.add(w)
            VocabWord.objects.update_or_create(word=w, created_by=None, defaults=dict(part_of_speech=pos, definition=df, example=ex, level=lv, topic=topic))
        for i, (title, slug, level, summ, content, qs) in enumerate(d.GRAMMAR):
            lesson, _ = GrammarLesson.objects.update_or_create(slug=slug, defaults=dict(title=title, level=level, summary=summ, content=content, order=i))
            make_quiz(f"{title} quiz", "grammar", level, qs, lesson=lesson)
        for slug, rows in d.READING_QUIZZES.items():
            art = Article.objects.get(slug=slug)
            make_quiz(f"Comprehension: {art.title}", "reading", art.level, rows, article=art)
        for title, slug, level, desc, transcript, qs in d.LISTENING:
            ex, _ = ListeningExercise.objects.update_or_create(slug=slug, defaults=dict(title=title, level=level, description=desc, transcript=transcript))
            make_quiz(f"Listening: {title}", "listening", level, qs, listening=ex)
        for title, prompt, level, mw in d.WRITING:
            WritingPrompt.objects.update_or_create(title=title, defaults=dict(prompt=prompt, level=level, min_words=mw))
        for title, prompt, tips, level in d.SPEAKING:
            SpeakingPrompt.objects.update_or_create(title=title, defaults=dict(prompt=prompt, tips=tips, level=level))
        self.stdout.write(self.style.SUCCESS(
            f"Content ready: {Article.objects.count()} articles, {VocabWord.objects.count()} words, {GrammarLesson.objects.count()} grammar lessons, "
            f"{Quiz.objects.count()} quizzes, {ListeningExercise.objects.count()} listening exercises."))

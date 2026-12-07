from django.contrib import admin
from . import models as m


class QuestionInline(admin.TabularInline):
    model = m.Question
    extra = 1


@admin.register(m.Quiz)
class QuizAdmin(admin.ModelAdmin):
    list_display = ("title", "kind", "level", "owner")
    list_filter = ("kind", "level")
    inlines = [QuestionInline]


@admin.register(m.Article)
class ArticleAdmin(admin.ModelAdmin):
    list_display = ("title", "level", "category")
    prepopulated_fields = {"slug": ("title",)}


@admin.register(m.GrammarLesson)
class LessonAdmin(admin.ModelAdmin):
    list_display = ("title", "level", "order")
    prepopulated_fields = {"slug": ("title",)}


@admin.register(m.ListeningExercise)
class ListenAdmin(admin.ModelAdmin):
    prepopulated_fields = {"slug": ("title",)}


admin.site.register(m.VocabWord)
admin.site.register(m.UserWord)
admin.site.register(m.QuizAttempt)
admin.site.register(m.WritingPrompt)
admin.site.register(m.WritingSubmission)
admin.site.register(m.SpeakingPrompt)
admin.site.register(m.SpeakingAttempt)

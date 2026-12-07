from django.urls import path
from . import views

app_name = "learning"
urlpatterns = [
    path("reading/", views.reading, name="reading"),
    path("reading/<slug:slug>/", views.article, name="article"),
    path("reading/<slug:slug>/complete/", views.article_complete, name="article_complete"),
    path("vocabulary/", views.vocab, name="vocab"),
    path("vocabulary/add/", views.vocab_add, name="vocab_add"),
    path("vocabulary/custom/", views.vocab_custom, name="vocab_custom"),
    path("vocabulary/review/", views.vocab_review, name="vocab_review"),
    path("vocabulary/grade/", views.vocab_grade, name="vocab_grade"),
    path("vocabulary/lookup/", views.vocab_lookup, name="vocab_lookup"),
    path("grammar/", views.grammar, name="grammar"),
    path("grammar/<slug:slug>/", views.lesson, name="lesson"),
    path("quizzes/", views.quizzes, name="quizzes"),
    path("quiz/<int:pk>/", views.quiz_take, name="quiz"),
    path("quiz/<int:pk>/result/<int:attempt_id>/", views.quiz_result, name="quiz_result"),
    path("listening/", views.listening, name="listening"),
    path("listening/<slug:slug>/", views.listen, name="listen"),
    path("writing/", views.writing, name="writing"),
    path("writing/free/", views.writing_practice, name="writing_free"),
    path("writing/submit/", views.writing_submit, name="writing_submit"),
    path("writing/<int:pk>/", views.writing_practice, name="writing_practice"),
    path("speaking/", views.speaking, name="speaking"),
    path("speaking/<int:pk>/", views.speaking_practice, name="speaking_practice"),
    path("speaking/<int:pk>/submit/", views.speaking_submit, name="speaking_submit"),
]

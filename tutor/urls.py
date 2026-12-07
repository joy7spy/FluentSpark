from django.urls import path
from . import views

app_name = "tutor"
urlpatterns = [
    path("", views.home, name="home"),
    path("new/", views.new_chat, name="new"),
    path("chat/<int:pk>/", views.chat, name="chat"),
    path("chat/<int:pk>/send/", views.send, name="send"),
    path("chat/<int:pk>/delete/", views.delete_chat, name="delete"),
    path("conversation/", views.conversation, name="conversation"),
    path("writing-assistant/", views.writing_assistant, name="writing_assistant"),
    path("api/writing/", views.writing_api, name="writing_api"),
    path("quiz-generator/", views.quiz_generator, name="quiz_generator"),
    path("plan/", views.plan, name="plan"),
    path("plan/toggle/", views.plan_toggle, name="plan_toggle"),
]

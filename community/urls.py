from django.urls import path
from . import views

app_name = "community"
urlpatterns = [
    path("", views.feed, name="feed"),
    path("new/", views.new_post, name="new"),
    path("post/<int:pk>/", views.post_detail, name="post"),
    path("post/<int:pk>/comment/", views.add_comment, name="comment"),
    path("post/<int:pk>/delete/", views.delete_post, name="delete_post"),
    path("comment/<int:pk>/delete/", views.delete_comment, name="delete_comment"),
    path("react/", views.react, name="react"),
    path("report/", views.report, name="report"),
    path("moderation/", views.moderation, name="moderation"),
    path("moderation/<int:pk>/<str:action>/", views.moderate, name="moderate"),
]

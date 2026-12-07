from django.urls import path
from . import views

app_name = "core"
urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("progress/", views.progress, name="progress"),
    path("achievements/", views.achievements, name="achievements"),
    path("notifications/", views.notifications, name="notifications"),
    path("notifications/read-all/", views.notifications_read_all, name="notifications_read_all"),
    path("bookmarks/", views.bookmarks, name="bookmarks"),
    path("bookmarks/toggle/", views.bookmark_toggle, name="bookmark_toggle"),
    path("search/", views.search, name="search"),
]

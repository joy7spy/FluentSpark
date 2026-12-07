from django.contrib import admin
from .models import Activity, Bookmark, Notification, UserAchievement

admin.site.register(Activity)
admin.site.register(UserAchievement)
admin.site.register(Notification)
admin.site.register(Bookmark)

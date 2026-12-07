from django.contrib import admin
from .models import Profile

@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "level", "xp", "streak", "alias")
    search_fields = ("user__username", "alias")

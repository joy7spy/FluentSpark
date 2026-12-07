from django.contrib import admin
from .models import Comment, Post, Reaction, Report

@admin.register(Post)
class PostAdmin(admin.ModelAdmin):
    list_display = ("title", "alias", "category", "hidden", "created")
    list_filter = ("hidden", "category")

@admin.register(Comment)
class CommentAdmin(admin.ModelAdmin):
    list_display = ("alias", "post", "hidden", "created")

admin.site.register(Reaction)
admin.site.register(Report)

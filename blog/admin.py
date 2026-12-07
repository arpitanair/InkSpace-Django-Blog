from django.contrib import admin
from django.db.models import Count

from .models import Category, Comment, Post

admin.site.site_header = "InkSpace editorial"
admin.site.site_title = "InkSpace Admin"
admin.site.index_title = "Stories, people & conversations"


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "story_count")
    search_fields = ("name", "description")
    readonly_fields = ("slug",)

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(_story_count=Count("posts"))

    @admin.display(description="Stories", ordering="_story_count")
    def story_count(self, obj):
        return obj._story_count


@admin.register(Post)
class PostAdmin(admin.ModelAdmin):
    list_display = ("title", "author", "category", "status", "published_at", "updated_at")
    list_filter = ("status", "category", "created_at")
    search_fields = ("title", "content", "author__username", "author__email")
    list_select_related = ("author", "category")
    readonly_fields = ("slug", "created_at", "updated_at")
    autocomplete_fields = ("author", "category")
    date_hierarchy = "created_at"
    save_on_top = True
    fieldsets = (
        ("Story", {"fields": ("title", "slug", "author", "category", "excerpt", "content", "cover_image", "cover_style")}),
        ("Publication", {"fields": ("status", "published_at", "created_at", "updated_at")}),
    )


@admin.action(description="Approve selected comments")
def approve_comments(modeladmin, request, queryset):
    updated = queryset.update(approved=True)
    modeladmin.message_user(request, f"Approved {updated} comment(s).")


@admin.action(description="Hide selected comments")
def hide_comments(modeladmin, request, queryset):
    updated = queryset.update(approved=False)
    modeladmin.message_user(request, f"Hidden {updated} comment(s).")


@admin.register(Comment)
class CommentAdmin(admin.ModelAdmin):
    list_display = ("__str__", "author", "post", "approved", "created_at")
    list_filter = ("approved", "created_at")
    search_fields = ("body", "author__username", "post__title")
    list_select_related = ("author", "post")
    readonly_fields = ("created_at",)
    autocomplete_fields = ("author", "post")
    actions = (approve_comments, hide_comments)

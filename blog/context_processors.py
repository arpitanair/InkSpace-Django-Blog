from django.db.models import Count, Q
from django.utils import timezone

from .models import Category, Post


def navigation(request):
    return {
        "nav_categories": Category.objects.annotate(
            published_count=Count("posts", filter=Q(posts__status=Post.Status.PUBLISHED, posts__published_at__lte=timezone.now()))
        ),
    }

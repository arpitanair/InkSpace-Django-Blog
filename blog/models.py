import math
from pathlib import Path
from uuid import uuid4

from django.conf import settings
from django.core.validators import MaxLengthValidator, MinLengthValidator
from django.db import IntegrityError, models, transaction
from django.db.models import Q
from django.urls import reverse
from django.utils import timezone
from django.utils.text import Truncator, slugify

from .validators import validate_cover_image


def post_cover_upload_path(instance, filename):
    """Keep user-provided filenames out of storage paths and response headers."""
    return f"covers/{uuid4().hex}{Path(filename).suffix.lower()}"


def unique_slug(instance, text):
    """Generate a readable, bounded slug without changing existing links."""
    field = instance._meta.get_field("slug")
    base = slugify(text)[: field.max_length] or "story"
    candidate = base
    suffix = 2
    others = type(instance).objects.exclude(pk=instance.pk)
    while others.filter(slug=candidate).exists():
        ending = f"-{suffix}"
        candidate = f"{base[: field.max_length - len(ending)]}{ending}"
        suffix += 1
    return candidate


class SluggedModel(models.Model):
    slug = models.SlugField(max_length=220, unique=True, editable=False)

    class Meta:
        abstract = True

    def save(self, *args, **kwargs):
        if self.slug:
            return super().save(*args, **kwargs)
        # The unique database constraint also protects simultaneous writers.
        # A nested transaction lets us retry the rare allocation collision.
        for attempt in range(5):
            self.slug = unique_slug(self, self.slug_source)
            try:
                with transaction.atomic():
                    return super().save(*args, **kwargs)
            except IntegrityError:
                if not type(self).objects.filter(slug=self.slug).exists() or attempt == 4:
                    raise
                self.slug = ""


class Category(SluggedModel):
    name = models.CharField(max_length=80, unique=True)
    description = models.CharField(max_length=240, blank=True)

    class Meta:
        ordering = ["name"]
        verbose_name_plural = "categories"

    @property
    def slug_source(self):
        return self.name

    def __str__(self):
        return self.name

    def get_absolute_url(self):
        return reverse("blog:category", kwargs={"slug": self.slug})


class PostQuerySet(models.QuerySet):
    def published(self):
        return self.filter(status=Post.Status.PUBLISHED, published_at__lte=timezone.now())


class Post(SluggedModel):
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        PUBLISHED = "published", "Published"

    class CoverStyle(models.TextChoices):
        INDIGO = "indigo", "Indigo / creative thinking"
        SAGE = "sage", "Sage / a slower pace"
        SAND = "sand", "Sand / fresh perspectives"
        ROSE = "rose", "Rose / human stories"

    title = models.CharField(max_length=200, validators=[MinLengthValidator(5)])
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="posts")
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name="posts")
    excerpt = models.CharField(max_length=300, blank=True)
    content = models.TextField(validators=[MinLengthValidator(40)])
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.DRAFT, db_index=True)
    cover_style = models.CharField(max_length=10, choices=CoverStyle.choices, default=CoverStyle.INDIGO)
    cover_image = models.ImageField(upload_to=post_cover_upload_path, validators=[validate_cover_image], blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    published_at = models.DateTimeField(null=True, blank=True, db_index=True)

    objects = PostQuerySet.as_manager()

    class Meta:
        ordering = ["-published_at", "-created_at", "-pk"]
        indexes = [models.Index(fields=["status", "-published_at"], name="post_status_published_idx")]
        constraints = [models.CheckConstraint(condition=Q(status__in=["draft", "published"]), name="post_valid_status")]

    @property
    def slug_source(self):
        return self.title

    @property
    def author_display_name(self):
        return self.author.get_full_name() or self.author.username

    @property
    def reading_time(self):
        return max(1, math.ceil(len(self.content.split()) / 220))

    @property
    def display_excerpt(self):
        return self.excerpt or Truncator(self.content).words(32)

    @property
    def fallback_cover_path(self):
        return f"images/{self.cover_style}.svg"

    @property
    def is_published(self):
        """Match the public queryset, including administrator-set release dates."""
        return self.status == self.Status.PUBLISHED and self.published_at is not None and self.published_at <= timezone.now()

    def __str__(self):
        return self.title

    def get_absolute_url(self):
        return reverse("blog:post_detail", kwargs={"slug": self.slug})

    def save(self, *args, **kwargs):
        if self.status == self.Status.PUBLISHED and self.published_at is None:
            self.published_at = timezone.now()
            if kwargs.get("update_fields") is not None:
                kwargs["update_fields"] = set(kwargs["update_fields"]) | {"published_at"}
        return super().save(*args, **kwargs)


class Comment(models.Model):
    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name="comments")
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="comments")
    body = models.TextField(validators=[MinLengthValidator(2), MaxLengthValidator(2000)])
    approved = models.BooleanField(default=False, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "pk"]

    @property
    def author_display_name(self):
        return self.author.get_full_name() or self.author.username

    def __str__(self):
        return f"{self.author} on {self.post}: {Truncator(self.body).chars(55)}"

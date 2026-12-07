from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse

from blog.models import Category, Comment, Post


User = get_user_model()
PASSWORD = "Sundial-Cobalt-27!"
ARTICLE_BODY = (
    "Good writing starts with careful observation. Give an idea room to develop, "
    "then share the practical details that will help someone else put it to work."
)


@override_settings(
    PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"],
    SECURE_SSL_REDIRECT=False,
    SESSION_COOKIE_SECURE=False,
    CSRF_COOKIE_SECURE=False,
    # Unit tests resolve source asset URLs without a preceding collectstatic.
    # Production continues to use the real compressed manifest storage.
    STORAGES={
        "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
        "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
    },
)
class BlogTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.author = User.objects.create_user("author", "author@example.com", PASSWORD)
        cls.other = User.objects.create_user("reader", "reader@example.com", PASSWORD)
        cls.staff = User.objects.create_user(
            "editor", "editor@example.com", PASSWORD, is_staff=True, is_superuser=True
        )
        cls.category = Category.objects.create(name="Technology")
        cls.other_category = Category.objects.create(name="Culture")
        cls.post = Post.objects.create(
            title="A thoughtful published article",
            content=ARTICLE_BODY,
            excerpt="An introduction to thoughtful writing.",
            author=cls.author,
            category=cls.category,
            status=Post.Status.PUBLISHED,
        )
        cls.draft = Post.objects.create(
            title="A private unpublished draft",
            content=ARTICLE_BODY,
            author=cls.author,
            category=cls.category,
            status=Post.Status.DRAFT,
        )

    def post_data(self, **changes):
        data = {
            "title": "A new article about meaningful work",
            "content": ARTICLE_BODY,
            "excerpt": "A concise description of this article.",
            "category": self.category.pk,
            "status": Post.Status.PUBLISHED,
            "cover_style": "indigo",
        }
        data.update(changes)
        return data

    def detail_url(self, post=None):
        return reverse("blog:post_detail", args=[(post or self.post).slug])

    def login_author(self):
        self.client.force_login(self.author)

    def assertLoginRequired(self, response):
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.url.startswith(reverse("blog:login") + "?next="))

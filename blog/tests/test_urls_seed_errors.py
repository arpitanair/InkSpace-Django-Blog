from io import StringIO
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import override_settings
from django.urls import resolve, reverse

from blog.models import Category, Comment, Post

from .base import BlogTestCase


class URLResolutionTests(BlogTestCase):
    def test_named_routes_resolve_to_expected_names(self):
        routes = {
            "home": ([], "/"),
            "category": ([self.category.slug], f"/category/{self.category.slug}/"),
            "post_create": ([], "/write/"),
            "dashboard": ([], "/dashboard/"),
            "register": ([], "/accounts/register/"),
            "login": ([], "/accounts/login/"),
            "logout": ([], "/accounts/logout/"),
            "post_detail": ([self.post.slug], f"/post/{self.post.slug}/"),
            "post_edit": ([self.post.slug], f"/post/{self.post.slug}/edit/"),
            "post_delete": ([self.post.slug], f"/post/{self.post.slug}/delete/"),
            "comment_create": ([self.post.slug], f"/post/{self.post.slug}/comment/"),
        }
        for name, (args, expected) in routes.items():
            with self.subTest(name=name):
                url = reverse(f"blog:{name}", args=args)
                self.assertEqual(url, expected)
                self.assertEqual(resolve(url).view_name, f"blog:{name}")

    def test_static_author_routes_are_not_captured_as_post_slugs(self):
        self.assertEqual(resolve("/write/").url_name, "post_create")
        self.assertEqual(resolve("/dashboard/").url_name, "dashboard")
        self.assertEqual(resolve("/accounts/login/").url_name, "login")


class ErrorPageTests(BlogTestCase):
    @override_settings(DEBUG=False)
    def test_custom_404_page(self):
        response = self.client.get("/a-page-that-does-not-exist/")
        self.assertEqual(response.status_code, 404)
        self.assertTemplateUsed(response, "404.html")
        self.assertContains(response, "InkSpace", status_code=404)

    @override_settings(DEBUG=False)
    def test_custom_403_page(self):
        self.client.force_login(self.other)
        response = self.client.get(reverse("blog:post_edit", args=[self.post.slug]))
        self.assertEqual(response.status_code, 403)
        self.assertTemplateUsed(response, "403.html")

    @override_settings(DEBUG=False)
    def test_custom_500_page(self):
        self.client.raise_request_exception = False
        # Raising from the public view exercises Django's real error handler.
        with patch("blog.views.Post.objects.published", side_effect=RuntimeError("simulated database failure")):
            response = self.client.get(reverse("blog:home"))
        self.assertEqual(response.status_code, 500)
        self.assertTemplateUsed(response, "500.html")
        self.assertNotContains(response, "simulated database failure", status_code=500)


class SeedDemoTests(BlogTestCase):
    def test_rerun_preserves_edited_demo_articles_and_category_names(self):
        call_command("seed_demo", stdout=StringIO())
        post = Post.objects.exclude(pk__in=[self.post.pk, self.draft.pk]).first()
        category = Category.objects.exclude(pk__in=[self.category.pk, self.other_category.pk]).first()
        post_count = Post.objects.count()
        category_count = Category.objects.count()
        original_slug = post.slug
        post.title = "A carefully revised demo article title"
        post.content = "An author has revised this article and this content must survive demo seeding."
        post.save()
        category.name = "A personally renamed demo category"
        category.save()
        call_command("seed_demo", stdout=StringIO())
        post.refresh_from_db()
        category.refresh_from_db()
        self.assertEqual(Post.objects.count(), post_count)
        self.assertEqual(Category.objects.count(), category_count)
        self.assertEqual(post.slug, original_slug)
        self.assertEqual(post.title, "A carefully revised demo article title")
        self.assertEqual(post.content, "An author has revised this article and this content must survive demo seeding.")
        self.assertEqual(category.name, "A personally renamed demo category")

    def test_seed_demo_is_idempotent_and_demo_authors_are_not_elevated(self):
        out = StringIO()
        call_command("seed_demo", stdout=out)
        first = {
            "users": get_user_model().objects.count(),
            "categories": Category.objects.count(),
            "posts": Post.objects.count(),
            "comments": Comment.objects.count(),
        }
        call_command("seed_demo", stdout=out)
        second = {
            "users": get_user_model().objects.count(),
            "categories": Category.objects.count(),
            "posts": Post.objects.count(),
            "comments": Comment.objects.count(),
        }
        self.assertEqual(first, second)
        self.assertGreater(first["posts"], 2)
        demo_users = get_user_model().objects.exclude(pk__in=[self.author.pk, self.other.pk, self.staff.pk])
        self.assertTrue(demo_users.exists())
        for user in demo_users:
            with self.subTest(user=user.username):
                self.assertFalse(user.is_staff)
                self.assertFalse(user.is_superuser)
                self.assertFalse(user.has_usable_password())

    def test_seed_generates_both_published_drafts_and_comment_states(self):
        call_command("seed_demo", stdout=StringIO())
        self.assertTrue(Post.objects.filter(status=Post.Status.PUBLISHED).exists())
        self.assertTrue(Post.objects.filter(status=Post.Status.DRAFT).exists())
        self.assertTrue(Comment.objects.filter(approved=True).exists())
        self.assertTrue(Comment.objects.filter(approved=False).exists())

from django.test import Client
from django.urls import reverse

from blog.models import Comment, Post

from .base import BlogTestCase, PASSWORD


class CommentTests(BlogTestCase):
    def comment_url(self, post=None):
        return reverse("blog:comment_create", args=[(post or self.post).slug])

    def test_only_approved_comments_are_public(self):
        Comment.objects.create(
            post=self.post, author=self.other, body="A visible approved contribution.", approved=True
        )
        Comment.objects.create(
            post=self.post, author=self.other, body="A private unreviewed contribution.", approved=False
        )
        response = self.client.get(self.detail_url())
        self.assertContains(response, "A visible approved contribution.")
        self.assertNotContains(response, "A private unreviewed contribution.")

    def test_anonymous_comment_submission_requires_login(self):
        response = self.client.post(self.comment_url(), {"body": "An anonymous comment."})
        self.assertLoginRequired(response)
        self.assertEqual(Comment.objects.count(), 0)

    def test_authenticated_submission_is_pending_and_redirects(self):
        self.client.force_login(self.other)
        response = self.client.post(self.comment_url(), {"body": "An insightful reader comment."})
        self.assertEqual(response.status_code, 302)
        comment = Comment.objects.get()
        self.assertEqual(comment.author, self.other)
        self.assertEqual(comment.post, self.post)
        self.assertFalse(comment.approved)
        self.assertNotContains(self.client.get(self.detail_url()), comment.body)

    def test_comment_author_cannot_self_approve_or_forge_post_author(self):
        self.client.force_login(self.other)
        self.client.post(
            self.comment_url(),
            {"body": "A forged approval attempt.", "approved": "true", "author": self.author.pk, "post": self.draft.pk},
        )
        comment = Comment.objects.get()
        self.assertEqual(comment.author, self.other)
        self.assertEqual(comment.post, self.post)
        self.assertFalse(comment.approved)

    def test_draft_comments_rejected_for_every_user(self):
        for user in (self.author, self.other, self.staff):
            self.client.force_login(user)
            with self.subTest(user=user.username):
                response = self.client.post(self.comment_url(self.draft), {"body": "Cannot comment on drafts."})
                self.assertIn(response.status_code, (403, 404))
        self.assertEqual(Comment.objects.count(), 0)

    def test_comment_creation_is_post_only(self):
        self.login_author()
        self.assertEqual(self.client.get(self.comment_url()).status_code, 405)

    def test_invalid_comment_is_not_saved(self):
        self.login_author()
        for body in ("", "  \n \t ", "x" * 2001):
            with self.subTest(length=len(body)):
                response = self.client.post(self.comment_url(), {"body": body})
                self.assertIn(response.status_code, (200, 400))
                self.assertEqual(Comment.objects.count(), 0)
                self.assertTrue(response.context["comment_form"].errors)

    def test_valid_maximum_length_comment(self):
        self.login_author()
        response = self.client.post(self.comment_url(), {"body": "x" * 2000})
        self.assertEqual(response.status_code, 302)
        self.assertEqual(len(Comment.objects.get().body), 2000)

    def test_comment_html_is_escaped(self):
        Comment.objects.create(
            post=self.post, author=self.other,
            body='<script>alert("comment")</script>', approved=True,
        )
        response = self.client.get(self.detail_url())
        self.assertNotContains(response, '<script>alert("comment")</script>')
        self.assertContains(response, "&lt;script&gt;")

    def test_admin_approval_action_publishes_comment(self):
        comment = Comment.objects.create(post=self.post, author=self.other, body="Ready for review.")
        self.client.force_login(self.staff)
        url = reverse("admin:blog_comment_changelist")
        response = self.client.post(
            url,
            {"action": "approve_comments", "_selected_action": [comment.pk], "index": 0},
            follow=True,
        )
        self.assertEqual(response.status_code, 200)
        comment.refresh_from_db()
        self.assertTrue(comment.approved)
        self.assertContains(self.client.get(self.detail_url()), comment.body)

    def test_regular_author_cannot_access_moderation_admin(self):
        self.login_author()
        response = self.client.get(reverse("admin:blog_comment_changelist"))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("admin:login"), response.url)


class CsrfProtectionTests(BlogTestCase):
    def setUp(self):
        self.csrf_client = Client(enforce_csrf_checks=True)

    def test_anonymous_registration_and_login_require_csrf_token(self):
        for route in ("blog:register", "blog:login"):
            with self.subTest(route=route):
                response = self.csrf_client.post(
                    reverse(route),
                    {"username": "newperson", "password": PASSWORD, "email": "new@example.com", "password1": PASSWORD, "password2": PASSWORD},
                )
                self.assertEqual(response.status_code, 403)

    def test_authenticated_mutations_require_csrf_token(self):
        self.csrf_client.force_login(self.author)
        urls = (
            reverse("blog:post_create"),
            reverse("blog:post_edit", args=[self.post.slug]),
            reverse("blog:post_delete", args=[self.post.slug]),
            reverse("blog:comment_create", args=[self.post.slug]),
            reverse("blog:logout"),
        )
        for url in urls:
            with self.subTest(url=url):
                response = self.csrf_client.post(url, self.post_data(body="A comment."))
                self.assertEqual(response.status_code, 403)
        self.assertEqual(Post.objects.count(), 2)
        self.assertEqual(Comment.objects.count(), 0)

    def test_real_csrf_token_allows_login_and_post_creation(self):
        self.csrf_client.get(reverse("blog:login"))
        token = self.csrf_client.cookies["csrftoken"].value
        response = self.csrf_client.post(
            reverse("blog:login"),
            {"username": self.author.username, "password": PASSWORD, "csrfmiddlewaretoken": token},
        )
        self.assertEqual(response.status_code, 302)
        # Django rotates the CSRF secret at login; use the fresh cookie.
        token = self.csrf_client.cookies["csrftoken"].value
        response = self.csrf_client.post(
            reverse("blog:post_create"),
            self.post_data(csrfmiddlewaretoken=token),
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(Post.objects.count(), 3)

    def test_invalid_csrf_token_rejected_even_when_cookie_exists(self):
        self.csrf_client.force_login(self.author)
        self.csrf_client.get(reverse("blog:post_create"))
        response = self.csrf_client.post(
            reverse("blog:post_create"), self.post_data(csrfmiddlewaretoken="x" * 64)
        )
        self.assertEqual(response.status_code, 403)

    def test_auth_pages_include_csrf_input(self):
        for route in ("blog:login", "blog:register"):
            with self.subTest(route=route):
                self.assertContains(self.client.get(reverse(route)), 'name="csrfmiddlewaretoken"')

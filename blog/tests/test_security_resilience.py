from unittest.mock import patch

from django.db import OperationalError
from django.test import Client, override_settings
from django.urls import reverse

from .base import BlogTestCase, PASSWORD


class ResponseSecurityTests(BlogTestCase):
    def test_public_pages_set_browser_security_headers(self):
        response = self.client.get(reverse("blog:home"))
        self.assertEqual(response["X-Frame-Options"], "DENY")
        self.assertEqual(response["X-Content-Type-Options"], "nosniff")
        self.assertEqual(response["Referrer-Policy"], "strict-origin-when-cross-origin")
        policy = response["Content-Security-Policy"]
        for directive in (
            "default-src 'self'", "script-src 'self'", "object-src 'none'",
            "base-uri 'self'", "form-action 'self'", "frame-ancestors 'none'",
        ):
            with self.subTest(directive=directive):
                self.assertIn(directive, policy)
        self.assertNotIn("'unsafe-eval'", policy)

    def test_sensitive_device_permissions_are_disabled(self):
        response = self.client.get(reverse("blog:home"))
        for permission in ("camera=()", "microphone=()", "geolocation=()"):
            self.assertIn(permission, response["Permissions-Policy"])

    def test_authenticated_session_cookie_is_httponly_and_same_site(self):
        response = self.client.post(
            reverse("blog:login"), {"username": self.author.username, "password": PASSWORD}
        )
        cookie = response.cookies["sessionid"]
        self.assertTrue(cookie["httponly"])
        self.assertEqual(cookie["samesite"], "Lax")

    def test_csrf_cookie_is_httponly(self):
        response = self.client.get(reverse("blog:login"))
        self.assertTrue(response.cookies["csrftoken"]["httponly"])

    @override_settings(SECURE_SSL_REDIRECT=True)
    def test_https_enforcement_redirects_insecure_request(self):
        response = self.client.get(reverse("blog:home"))
        self.assertEqual(response.status_code, 301)
        self.assertTrue(response.url.startswith("https://"))

    @override_settings(DEBUG=False)
    def test_csrf_rejection_has_branded_recovery_page(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.author)
        response = client.post(reverse("blog:post_create"), self.post_data())
        self.assertEqual(response.status_code, 403)
        self.assertTemplateUsed(response, "403.html")
        self.assertTrue(response.context["csrf_failure"])
        self.assertContains(response, "InkSpace", status_code=403)
        self.assertNotContains(response, "csrf_failure", status_code=403)
        self.assertNotContains(response, "CSRF cookie not set", status_code=403)
        self.assertContains(response, f'href="{reverse("blog:home")}"', status_code=403)

    def test_comment_csrf_recovery_returns_to_article_comments(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.author)
        response = client.post(
            reverse("blog:comment_create", args=[self.post.slug]), {"body": "A response."}
        )
        target = self.detail_url() + "#comments"
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.context["csrf_recovery_url"], target)
        self.assertContains(response, f'href="{target}"', status_code=403)
        self.assertEqual(client.get(self.detail_url()).status_code, 200)

    def test_logout_csrf_recovery_returns_to_home(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.author)
        response = client.post(reverse("blog:logout"))
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.context["csrf_recovery_url"], reverse("blog:home"))
        self.assertContains(response, f'href="{reverse("blog:home")}"', status_code=403)

    @override_settings(DEBUG=False)
    def test_database_outage_still_renders_custom_500_page(self):
        self.client.raise_request_exception = False
        with patch(
            "django.db.backends.utils.CursorWrapper.execute",
            side_effect=OperationalError("private database outage diagnostics"),
        ):
            response = self.client.get(reverse("blog:home"))
        self.assertEqual(response.status_code, 500)
        self.assertTemplateUsed(response, "500.html")
        self.assertContains(response, "InkSpace", status_code=500)
        self.assertNotContains(response, "private database outage diagnostics", status_code=500)
        self.assertNotContains(response, "OperationalError", status_code=500)

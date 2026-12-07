from django.contrib.auth import get_user_model
from django.urls import reverse

from .base import BlogTestCase, PASSWORD


User = get_user_model()


class AuthenticationTests(BlogTestCase):
    def registration_data(self, **changes):
        data = {
            "username": "newwriter",
            "email": "newwriter@example.com",
            "password1": PASSWORD,
            "password2": PASSWORD,
        }
        data.update(changes)
        return data

    def test_registration_page_is_public(self):
        self.assertEqual(self.client.get(reverse("blog:register")).status_code, 200)

    def test_registration_creates_hashed_password_and_logs_in(self):
        response = self.client.post(reverse("blog:register"), self.registration_data())
        self.assertRedirects(response, reverse("blog:dashboard"))
        user = User.objects.get(username="newwriter")
        self.assertTrue(user.check_password(PASSWORD))
        self.assertNotEqual(user.password, PASSWORD)
        self.assertEqual(str(user.pk), self.client.session["_auth_user_id"])
        self.assertFalse(user.is_staff)

    def test_registration_rejects_invalid_data_without_creating_user(self):
        cases = [
            {"username": ""},
            {"email": ""},
            {"email": "invalid-address"},
            {"password2": "A-different-secret-77!"},
            {"password1": "123", "password2": "123"},
            {"username": "author"},
            {"username": "AUTHOR"},
            {"email": "AUTHOR@EXAMPLE.COM"},
        ]
        for changes in cases:
            with self.subTest(changes=changes):
                response = self.client.post(
                    reverse("blog:register"), self.registration_data(**changes)
                )
                self.assertIn(response.status_code, (200, 400))
                self.assertEqual(User.objects.count(), 3)
                self.assertNotIn("_auth_user_id", self.client.session)

    def test_registration_cannot_create_staff_via_extra_parameters(self):
        self.client.post(
            reverse("blog:register"),
            self.registration_data(is_staff="true", is_superuser="true"),
        )
        user = User.objects.get(username="newwriter")
        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_superuser)

    def test_login_page_is_public(self):
        self.assertEqual(self.client.get(reverse("blog:login")).status_code, 200)

    def test_valid_login(self):
        response = self.client.post(
            reverse("blog:login"), {"username": "author", "password": PASSWORD}
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(str(self.author.pk), self.client.session["_auth_user_id"])

    def test_invalid_login_does_not_create_session(self):
        response = self.client.post(
            reverse("blog:login"), {"username": "author", "password": "incorrect"}
        )
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("_auth_user_id", self.client.session)
        self.assertTrue(response.context["form"].errors)

    def test_login_respects_internal_next(self):
        target = reverse("blog:post_create")
        response = self.client.post(
            reverse("blog:login"),
            {"username": "author", "password": PASSWORD, "next": target},
        )
        self.assertRedirects(response, target)

    def test_login_rejects_external_next(self):
        for target in ("https://evil.example/", "//evil.example/"):
            with self.subTest(target=target):
                self.client.logout()
                response = self.client.post(
                    reverse("blog:login"),
                    {"username": "author", "password": PASSWORD, "next": target},
                )
                self.assertEqual(response.status_code, 302)
                self.assertNotIn("evil.example", response.url)

    def test_logout_requires_post(self):
        self.login_author()
        self.assertEqual(self.client.get(reverse("blog:logout")).status_code, 405)
        self.assertIn("_auth_user_id", self.client.session)

    def test_post_logout_ends_session(self):
        self.login_author()
        response = self.client.post(reverse("blog:logout"))
        self.assertEqual(response.status_code, 302)
        self.assertNotIn("_auth_user_id", self.client.session)

from datetime import timedelta
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from django.urls import resolve, reverse
from django.utils import timezone
from PIL import Image

from blog.forms import PostForm
from blog.models import Post

from .base import ARTICLE_BODY, BlogTestCase


def cover_file(image_format="PNG", filename=None, dimensions=(48, 32)):
    buffer = BytesIO()
    Image.new("RGB", dimensions, "#5550a8").save(buffer, format=image_format)
    extension = {"JPEG": "jpg", "PNG": "png", "WEBP": "webp"}[image_format]
    content_type = {"JPEG": "image/jpeg", "PNG": "image/png", "WEBP": "image/webp"}[image_format]
    return SimpleUploadedFile(filename or f"cover.{extension}", buffer.getvalue(), content_type=content_type)


class AuthorProfileTests(BlogTestCase):
    def profile_url(self, author=None):
        return reverse("blog:author_detail", args=[(author or self.author).username])

    def test_public_profile_displays_only_currently_published_posts(self):
        future = Post.objects.create(
            title="An embargoed future article", content=ARTICLE_BODY,
            author=self.author, category=self.category, status=Post.Status.PUBLISHED,
            published_at=timezone.now() + timedelta(days=1),
        )
        foreign = Post.objects.create(
            title="A different author's public article", content=ARTICLE_BODY,
            author=self.other, category=self.category, status=Post.Status.PUBLISHED,
        )
        response = self.client.get(self.profile_url())
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["profile_author"], self.author)
        self.assertEqual(response.context["total_posts"], 1)
        self.assertContains(response, self.post.title)
        for post in (self.draft, future, foreign):
            self.assertNotContains(response, post.title)
        self.assertNotContains(response, self.author.email)

    def test_profile_does_not_reveal_drafts_even_to_their_author(self):
        self.login_author()
        response = self.client.get(self.profile_url())
        self.assertNotContains(response, self.draft.title)
        self.assertEqual(response.context["total_posts"], 1)

    def test_profile_paginates_five_posts_at_a_time(self):
        for number in range(7):
            Post.objects.create(
                title=f"Author profile pagination story {number}", content=ARTICLE_BODY,
                author=self.author, category=self.category, status=Post.Status.PUBLISHED,
            )
        first = self.client.get(self.profile_url())
        second = self.client.get(self.profile_url(), {"page": 2})
        self.assertEqual(first.context["total_posts"], 8)
        self.assertEqual(len(first.context["page_obj"]), 5)
        self.assertEqual(len(second.context["page_obj"]), 3)
        first_ids = {post.pk for post in first.context["page_obj"]}
        second_ids = {post.pk for post in second.context["page_obj"]}
        self.assertFalse(first_ids & second_ids)

    def test_existing_author_without_posts_has_a_public_empty_state(self):
        response = self.client.get(self.profile_url(self.other))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["total_posts"], 0)
        self.assertNotContains(response, self.other.email)

    def test_unknown_author_is_404(self):
        response = self.client.get(reverse("blog:author_detail", args=["missing-author-name"]))
        self.assertEqual(response.status_code, 404)

    def test_profile_escapes_author_display_name(self):
        self.author.first_name = '<script>alert("profile")</script>'
        self.author.save()
        response = self.client.get(self.profile_url())
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, '<script>alert("profile")</script>')
        self.assertContains(response, "&lt;script&gt;")

    def test_author_profile_route_is_namespaced(self):
        self.assertEqual(resolve(self.profile_url()).view_name, "blog:author_detail")

    def test_article_and_home_link_to_the_author_profile(self):
        for url in (reverse("blog:home"), self.detail_url()):
            with self.subTest(url=url):
                self.assertContains(self.client.get(url), f'href="{self.profile_url()}"')


class CoverImageTests(BlogTestCase):
    def setUp(self):
        self.media_directory = TemporaryDirectory(prefix="inkspace-tests-")
        self.addCleanup(self.media_directory.cleanup)
        self.media_settings = override_settings(MEDIA_ROOT=self.media_directory.name)
        self.media_settings.enable()
        self.addCleanup(self.media_settings.disable)

    def create_uploaded_post(self, status=Post.Status.PUBLISHED):
        self.login_author()
        response = self.client.post(
            reverse("blog:post_create"),
            self.post_data(status=status, cover_image=cover_file()),
        )
        self.assertEqual(response.status_code, 302)
        return Post.objects.get(title=self.post_data()["title"])

    def cover_url(self, post):
        return reverse("blog:cover_image", kwargs={"path": post.cover_image.name})

    def test_editor_uses_multipart_encoding_and_optional_image_field(self):
        self.login_author()
        response = self.client.get(reverse("blog:post_create"))
        self.assertContains(response, 'enctype="multipart/form-data"')
        self.assertContains(response, 'name="cover_image"')
        self.assertFalse(PostForm().fields["cover_image"].required)

    def test_multipart_create_stores_real_image_and_displays_its_gated_url(self):
        post = self.create_uploaded_post()
        self.assertTrue(post.cover_image)
        self.assertTrue(Path(post.cover_image.path).is_file())
        self.assertContains(self.client.get(self.detail_url(post)), self.cover_url(post))

    def test_public_cover_serves_valid_image_inline(self):
        post = self.create_uploaded_post()
        self.client.logout()
        response = self.client.get(self.cover_url(post))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"].split(";")[0], "image/png")
        self.assertNotIn("attachment", response.get("Content-Disposition", ""))
        body = b"".join(response.streaming_content)
        response.close()
        with Image.open(BytesIO(body)) as image:
            self.assertEqual(image.format, "PNG")
            self.assertEqual(image.size, (48, 32))

    def test_draft_cover_is_private_even_when_direct_url_is_known(self):
        post = self.create_uploaded_post(status=Post.Status.DRAFT)
        url = self.cover_url(post)
        owner_response = self.client.get(url)
        self.assertEqual(owner_response.status_code, 200)
        owner_response.close()
        self.client.logout()
        self.assertEqual(self.client.get(url).status_code, 404)
        for user in (self.other, self.staff):
            self.client.force_login(user)
            with self.subTest(user=user.username):
                self.assertEqual(self.client.get(url).status_code, 404)

    def test_publishing_draft_makes_its_existing_cover_public(self):
        post = self.create_uploaded_post(status=Post.Status.DRAFT)
        self.client.post(reverse("blog:post_edit", args=[post.slug]), self.post_data())
        post.refresh_from_db()
        self.client.logout()
        response = self.client.get(self.cover_url(post))
        self.assertEqual(response.status_code, 200)
        response.close()

    def test_unpublishing_removes_public_access_to_existing_cover(self):
        post = self.create_uploaded_post()
        self.client.post(
            reverse("blog:post_edit", args=[post.slug]), self.post_data(status=Post.Status.DRAFT)
        )
        self.client.logout()
        self.assertEqual(self.client.get(self.cover_url(post)).status_code, 404)

    def test_future_dated_cover_is_private_until_publication(self):
        post = self.create_uploaded_post()
        Post.objects.filter(pk=post.pk).update(published_at=timezone.now() + timedelta(days=1))
        url = self.cover_url(post)
        self.client.logout()
        self.assertEqual(self.client.get(url).status_code, 404)
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(url).status_code, 404)
        self.login_author()
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        response.close()

    def test_edit_can_replace_cover_image(self):
        post = self.create_uploaded_post()
        old_name = post.cover_image.name
        response = self.client.post(
            reverse("blog:post_edit", args=[post.slug]),
            self.post_data(cover_image=cover_file("JPEG", dimensions=(64, 48))),
        )
        self.assertEqual(response.status_code, 302)
        post.refresh_from_db()
        self.assertNotEqual(post.cover_image.name, old_name)
        with Image.open(post.cover_image.path) as image:
            self.assertEqual(image.format, "JPEG")
        self.assertEqual(self.client.get(reverse("blog:cover_image", kwargs={"path": old_name})).status_code, 404)

    def test_edit_without_new_upload_preserves_existing_cover(self):
        post = self.create_uploaded_post()
        original_name = post.cover_image.name
        self.client.post(reverse("blog:post_edit", args=[post.slug]), self.post_data())
        post.refresh_from_db()
        self.assertEqual(post.cover_image.name, original_name)

    def test_editor_can_clear_optional_cover_and_old_url_becomes_inaccessible(self):
        post = self.create_uploaded_post()
        old_url = self.cover_url(post)
        response = self.client.post(
            reverse("blog:post_edit", args=[post.slug]), self.post_data(**{"cover_image-clear": "on"})
        )
        self.assertEqual(response.status_code, 302)
        post.refresh_from_db()
        self.assertFalse(post.cover_image)
        self.assertEqual(self.client.get(old_url).status_code, 404)

    def test_cover_responses_prevent_browser_caching_and_mime_sniffing(self):
        post = self.create_uploaded_post(status=Post.Status.DRAFT)
        response = self.client.get(self.cover_url(post))
        self.assertEqual(response.status_code, 200)
        self.assertIn("no-store", response["Cache-Control"])
        self.assertEqual(response["X-Content-Type-Options"], "nosniff")
        response.close()

    def test_image_is_optional_and_palette_fallback_renders(self):
        self.login_author()
        response = self.client.post(reverse("blog:post_create"), self.post_data())
        self.assertEqual(response.status_code, 302)
        post = Post.objects.get(title=self.post_data()["title"])
        self.assertFalse(post.cover_image)
        self.assertContains(self.client.get(self.detail_url(post)), "/static/images/indigo")

    def test_jpeg_png_and_webp_are_supported(self):
        for image_format in ("JPEG", "PNG", "WEBP"):
            with self.subTest(image_format=image_format):
                form = PostForm(data=self.post_data(), files={"cover_image": cover_file(image_format)})
                self.assertTrue(form.is_valid(), form.errors)

    def test_svg_and_non_image_bytes_cannot_be_uploaded_as_covers(self):
        for filename, body, content_type in (
            ("cover.svg", b'<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>', "image/svg+xml"),
            ("cover.png", b"This is text pretending to be a PNG.", "image/png"),
            ("cover.jpg", b"<script>alert(1)</script>", "image/jpeg"),
        ):
            with self.subTest(filename=filename):
                upload = SimpleUploadedFile(filename, body, content_type=content_type)
                form = PostForm(data=self.post_data(), files={"cover_image": upload})
                self.assertFalse(form.is_valid())
                self.assertIn("cover_image", form.errors)

    def test_valid_but_unsupported_gif_is_rejected(self):
        buffer = BytesIO()
        Image.new("RGB", (48, 32)).save(buffer, format="GIF")
        upload = SimpleUploadedFile("cover.gif", buffer.getvalue(), content_type="image/gif")
        form = PostForm(data=self.post_data(), files={"cover_image": upload})
        self.assertFalse(form.is_valid())
        self.assertIn("cover_image", form.errors)

    def test_mismatched_image_extension_is_rejected(self):
        form = PostForm(data=self.post_data(), files={"cover_image": cover_file("PNG", filename="pretending.jpg")})
        self.assertFalse(form.is_valid())
        self.assertIn("cover_image", form.errors)

    def test_image_exceeding_five_mebibytes_is_rejected(self):
        upload = cover_file()
        body = upload.read() + b"\0" * (5 * 1024 * 1024)
        oversized = SimpleUploadedFile("large.png", body, content_type="image/png")
        form = PostForm(data=self.post_data(), files={"cover_image": oversized})
        self.assertFalse(form.is_valid())
        self.assertIn("cover_image", form.errors)

    def test_dimension_and_pixel_limits_are_enforced(self):
        for dimensions in ((6001, 2), (2, 6001), (5001, 5001)):
            with self.subTest(dimensions=dimensions):
                form = PostForm(data=self.post_data(), files={"cover_image": cover_file(dimensions=dimensions)})
                self.assertFalse(form.is_valid())
                self.assertIn("cover_image", form.errors)

    def test_invalid_upload_does_not_create_post_or_persist_file(self):
        self.login_author()
        response = self.client.post(
            reverse("blog:post_create"),
            self.post_data(cover_image=SimpleUploadedFile("bad.png", b"not an image", content_type="image/png")),
        )
        self.assertIn(response.status_code, (200, 400))
        self.assertEqual(Post.objects.count(), 2)
        self.assertEqual(list(Path(self.media_directory.name).rglob("*")), [])

    def test_other_author_cannot_replace_cover(self):
        post = self.create_uploaded_post()
        original_name = post.cover_image.name
        self.client.force_login(self.other)
        response = self.client.post(
            reverse("blog:post_edit", args=[post.slug]), self.post_data(cover_image=cover_file("JPEG"))
        )
        self.assertEqual(response.status_code, 403)
        post.refresh_from_db()
        self.assertEqual(post.cover_image.name, original_name)

    def test_unmapped_or_traversal_paths_never_serve_arbitrary_files(self):
        unrelated = Path(self.media_directory.name) / "private-notes.txt"
        unrelated.write_text("A private file outside any article.", encoding="utf-8")
        for path in ("private-notes.txt", "missing.png", "../.env", "covers/../../.env"):
            with self.subTest(path=path):
                response = self.client.get(reverse("blog:cover_image", kwargs={"path": path}))
                self.assertEqual(response.status_code, 404)
                self.assertNotContains(response, "A private file outside any article.", status_code=404)

    def test_deleted_article_cover_url_is_no_longer_accessible(self):
        post = self.create_uploaded_post()
        url = self.cover_url(post)
        self.client.post(reverse("blog:post_delete", args=[post.slug]))
        self.assertEqual(self.client.get(url).status_code, 404)

    def test_missing_file_on_disk_is_a_safe_404(self):
        post = self.create_uploaded_post()
        Path(post.cover_image.path).unlink()
        self.assertEqual(self.client.get(self.cover_url(post)).status_code, 404)

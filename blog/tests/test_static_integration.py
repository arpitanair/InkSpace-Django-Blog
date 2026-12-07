from html.parser import HTMLParser
from tempfile import TemporaryDirectory
from unittest.mock import patch
from urllib.parse import urlsplit

from django.core.management import call_command
from django.test import Client, override_settings
from django.urls import reverse

from blog.models import Post

from .base import ARTICLE_BODY, BlogTestCase


class AssetReferenceParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.urls = set()

    def handle_starttag(self, tag, attrs):
        for name, value in attrs:
            if name in ("src", "href") and value and value.startswith("/static/"):
                self.urls.add(urlsplit(value).path)


class ProductionStaticIntegrationTests(BlogTestCase):
    def test_collected_manifest_assets_render_and_serve_on_all_page_types(self):
        """Exercise the deployment storage instead of the test source-URL override."""
        for style in ("sage", "sand", "rose"):
            Post.objects.create(
                title=f"A production cover using {style}", content=ARTICLE_BODY,
                author=self.author, category=self.category, status=Post.Status.PUBLISHED,
                cover_style=style,
            )
        with TemporaryDirectory(prefix="inkspace-collected-") as static_root:
            with override_settings(
                DEBUG=False,
                STATIC_ROOT=static_root,
                WHITENOISE_KEEP_ONLY_HASHED_FILES=True,
                STORAGES={
                    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
                    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"},
                },
            ):
                call_command("collectstatic", interactive=False, verbosity=0)
                client = Client()
                parser = AssetReferenceParser()

                def check_page(url, expected_status=200):
                    response = client.get(url)
                    self.assertEqual(response.status_code, expected_status, url)
                    parser.feed(response.content.decode())
                    return response

                for url in (
                    reverse("blog:home"),
                    reverse("blog:category", args=[self.category.slug]),
                    reverse("blog:home") + "?q=production",
                    self.detail_url(),
                    reverse("blog:author_detail", args=[self.author.username]),
                    reverse("blog:login"),
                    reverse("blog:register"),
                ):
                    with self.subTest(url=url):
                        check_page(url)
                client.force_login(self.author)
                for url in (
                    reverse("blog:dashboard"),
                    reverse("blog:post_create"),
                    reverse("blog:post_edit", args=[self.post.slug]),
                    reverse("blog:post_delete", args=[self.post.slug]),
                    self.detail_url(self.draft),
                ):
                    with self.subTest(url=url):
                        check_page(url)
                client.force_login(self.other)
                check_page(reverse("blog:post_edit", args=[self.post.slug]), 403)
                check_page("/missing-production-page/", 404)
                client.raise_request_exception = False
                with patch("blog.views.Post.objects.published", side_effect=RuntimeError("deployment test")):
                    check_page(reverse("blog:home"), 500)

                self.assertTrue(parser.urls)
                self.assertTrue(any("/static/css/inkspace." in path for path in parser.urls))
                self.assertNotIn("/static/css/inkspace.css", parser.urls)
                for path in parser.urls:
                    with self.subTest(asset=path):
                        response = client.get(path)
                        self.assertEqual(response.status_code, 200)
                        response.close()

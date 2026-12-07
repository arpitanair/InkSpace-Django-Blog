from datetime import timedelta
from html.parser import HTMLParser
import warnings

from django.core.paginator import UnorderedObjectListWarning
from django.urls import reverse
from django.utils import timezone

from blog.models import Post

from .base import ARTICLE_BODY, BlogTestCase


class StoryHeadingParser(HTMLParser):
    """Read rendered headings without depending on the page's layout classes."""

    def __init__(self):
        super().__init__()
        self.headings = []
        self.current = None

    def handle_starttag(self, tag, attrs):
        if tag in ("h2", "h3"):
            self.current = []

    def handle_data(self, data):
        if self.current is not None:
            self.current.append(data)

    def handle_endtag(self, tag):
        if tag in ("h2", "h3") and self.current is not None:
            self.headings.append("".join(self.current).strip())
            self.current = None


class PublishedVisibilityTests(BlogTestCase):
    def test_home_lists_published_articles_only(self):
        response = self.client.get(reverse("blog:home"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.post.title)
        self.assertNotContains(response, self.draft.title)

    def test_published_detail_is_public(self):
        self.assertContains(self.client.get(self.detail_url()), self.post.content)

    def test_draft_is_private_to_author(self):
        self.assertEqual(self.client.get(self.detail_url(self.draft)).status_code, 404)
        for user in (self.other, self.staff):
            with self.subTest(user=user.username):
                self.client.force_login(user)
                self.assertEqual(
                    self.client.get(self.detail_url(self.draft)).status_code, 404
                )
        self.login_author()
        self.assertContains(self.client.get(self.detail_url(self.draft)), self.draft.title)

    def test_own_drafts_do_not_appear_in_public_listing_or_search(self):
        self.login_author()
        self.assertNotContains(self.client.get(reverse("blog:home")), self.draft.title)
        response = self.client.get(reverse("blog:home"), {"q": "private unpublished"})
        self.assertNotContains(response, self.draft.title)
        self.assertEqual(response.context["page_obj"].paginator.count, 0)

    def test_missing_article_is_404(self):
        response = self.client.get(reverse("blog:post_detail", args=["missing-story"]))
        self.assertEqual(response.status_code, 404)

    def test_article_html_is_escaped(self):
        self.post.content = '<script>alert("unsafe")</script> ' + ARTICLE_BODY
        self.post.title = '<img src=x onerror="alert(1)">'
        self.post.save()
        response = self.client.get(self.detail_url())
        self.assertNotContains(response, '<script>alert("unsafe")</script>')
        self.assertNotContains(response, '<img src=x onerror="alert(1)">')
        self.assertContains(response, "&lt;script&gt;")

    def test_future_publication_is_private_until_its_publication_time(self):
        Post.objects.filter(pk=self.post.pk).update(published_at=timezone.now() + timedelta(days=1))
        self.assertNotContains(self.client.get(reverse("blog:home")), self.post.title)
        self.assertEqual(self.client.get(self.detail_url()).status_code, 404)
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(self.detail_url()).status_code, 404)
        self.login_author()
        response = self.client.get(self.detail_url())
        self.assertEqual(response.status_code, 200)
        comment_url = reverse("blog:comment_create", args=[self.post.slug])
        self.assertNotContains(response, f'action="{comment_url}"')
        self.assertEqual(self.client.post(comment_url, {"body": "Too soon to comment."}).status_code, 404)


class PostMutationTests(BlogTestCase):
    def test_anonymous_author_views_require_login(self):
        for url in (
            reverse("blog:post_create"),
            reverse("blog:dashboard"),
            reverse("blog:post_edit", args=[self.post.slug]),
            reverse("blog:post_delete", args=[self.post.slug]),
        ):
            with self.subTest(url=url):
                self.assertLoginRequired(self.client.get(url))

    def test_anonymous_cannot_create_post(self):
        self.assertLoginRequired(
            self.client.post(reverse("blog:post_create"), self.post_data())
        )
        self.assertEqual(Post.objects.count(), 2)

    def test_author_can_create_published_post(self):
        self.login_author()
        response = self.client.post(reverse("blog:post_create"), self.post_data())
        post = Post.objects.get(title=self.post_data()["title"])
        self.assertEqual(post.author, self.author)
        self.assertEqual(post.status, Post.Status.PUBLISHED)
        self.assertIsNotNone(post.published_at)
        self.assertRedirects(response, self.detail_url(post))

    def test_author_can_save_and_open_private_draft(self):
        self.login_author()
        response = self.client.post(
            reverse("blog:post_create"), self.post_data(status=Post.Status.DRAFT)
        )
        post = Post.objects.get(title=self.post_data()["title"])
        self.assertEqual(post.status, Post.Status.DRAFT)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.client.get(response.url).status_code, 200)
        self.assertEqual(self.client.get(self.detail_url(post)).status_code, 200)
        self.client.logout()
        self.assertEqual(self.client.get(self.detail_url(post)).status_code, 404)

    def test_post_creation_ignores_forged_author_and_slug(self):
        self.login_author()
        self.client.post(
            reverse("blog:post_create"),
            self.post_data(author=self.other.pk, slug="forged-slug", id=self.post.pk),
        )
        post = Post.objects.get(title=self.post_data()["title"])
        self.assertEqual(post.author, self.author)
        self.assertNotEqual(post.pk, self.post.pk)
        self.assertNotEqual(post.slug, "forged-slug")

    def test_author_can_edit_own_post(self):
        self.login_author()
        old_slug = self.post.slug
        response = self.client.post(
            reverse("blog:post_edit", args=[old_slug]),
            self.post_data(title="An updated article title", category=self.other_category.pk),
        )
        self.post.refresh_from_db()
        self.assertEqual(self.post.title, "An updated article title")
        self.assertEqual(self.post.category, self.other_category)
        self.assertEqual(self.post.slug, old_slug)
        self.assertRedirects(response, self.detail_url())

    def test_author_can_publish_draft(self):
        self.login_author()
        self.client.post(
            reverse("blog:post_edit", args=[self.draft.slug]), self.post_data()
        )
        self.draft.refresh_from_db()
        self.assertEqual(self.draft.status, Post.Status.PUBLISHED)
        self.assertIsNotNone(self.draft.published_at)
        self.client.logout()
        self.assertEqual(self.client.get(self.detail_url(self.draft)).status_code, 200)

    def test_author_can_unpublish_post_without_broken_redirect(self):
        self.login_author()
        response = self.client.post(
            reverse("blog:post_edit", args=[self.post.slug]),
            self.post_data(status=Post.Status.DRAFT),
        )
        self.post.refresh_from_db()
        self.assertEqual(self.post.status, Post.Status.DRAFT)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.client.get(response.url).status_code, 200)
        self.client.logout()
        self.assertEqual(self.client.get(self.detail_url()).status_code, 404)

    def test_other_users_cannot_get_or_post_edit_delete(self):
        original_title = self.post.title
        for user in (self.other, self.staff):
            self.client.force_login(user)
            for route in ("blog:post_edit", "blog:post_delete"):
                url = reverse(route, args=[self.post.slug])
                with self.subTest(user=user.username, route=route):
                    self.assertEqual(self.client.get(url).status_code, 403)
                    self.assertEqual(self.client.post(url, self.post_data()).status_code, 403)
        self.post.refresh_from_db()
        self.assertEqual(self.post.title, original_title)

    def test_other_users_cannot_discover_private_drafts_through_edit_delete(self):
        for user in (self.other, self.staff):
            self.client.force_login(user)
            for route in ("blog:post_edit", "blog:post_delete"):
                url = reverse(route, args=[self.draft.slug])
                with self.subTest(user=user.username, route=route):
                    self.assertEqual(self.client.get(url).status_code, 404)
                    self.assertEqual(self.client.post(url, self.post_data()).status_code, 404)
        self.assertTrue(Post.objects.filter(pk=self.draft.pk).exists())

    def test_forged_ownership_cannot_reassign_on_edit(self):
        self.login_author()
        self.client.post(
            reverse("blog:post_edit", args=[self.post.slug]),
            self.post_data(author=self.other.pk),
        )
        self.post.refresh_from_db()
        self.assertEqual(self.post.author, self.author)

    def test_delete_get_only_confirms_then_post_deletes(self):
        self.login_author()
        url = reverse("blog:post_delete", args=[self.post.slug])
        self.assertEqual(self.client.get(url).status_code, 200)
        self.assertTrue(Post.objects.filter(pk=self.post.pk).exists())
        response = self.client.post(url)
        self.assertRedirects(response, reverse("blog:dashboard"))
        self.assertFalse(Post.objects.filter(pk=self.post.pk).exists())

    def test_invalid_post_forms_do_not_create(self):
        self.login_author()
        for changes in (
            {"title": ""},
            {"title": "Tiny"},
            {"title": "     "},
            {"content": "short"},
            {"content": " " * 100},
            {"category": 999999},
            {"category": ""},
            {"status": "forged"},
            {"cover_style": "invalid"},
        ):
            with self.subTest(changes=changes):
                response = self.client.post(
                    reverse("blog:post_create"), self.post_data(**changes)
                )
                self.assertIn(response.status_code, (200, 400))
                self.assertTrue(response.context["form"].errors)
                self.assertEqual(Post.objects.count(), 2)

    def test_invalid_edit_does_not_change_existing_post(self):
        self.login_author()
        title = self.post.title
        response = self.client.post(
            reverse("blog:post_edit", args=[self.post.slug]),
            self.post_data(title=""),
        )
        self.assertIn(response.status_code, (200, 400))
        self.post.refresh_from_db()
        self.assertEqual(self.post.title, title)

    def test_dashboard_contains_only_own_posts_and_correct_counts(self):
        Post.objects.create(
            title="Another writer's published article", content=ARTICLE_BODY,
            author=self.other, category=self.category, status=Post.Status.PUBLISHED,
        )
        self.login_author()
        response = self.client.get(reverse("blog:dashboard"))
        self.assertContains(response, self.post.title)
        self.assertContains(response, self.draft.title)
        self.assertNotContains(response, "Another writer&#x27;s published article")
        self.assertEqual(response.context["total_count"], 2)
        self.assertEqual(response.context["published_count"], 1)
        self.assertEqual(response.context["draft_count"], 1)

    def test_dashboard_status_filter_selects_only_matching_own_posts(self):
        self.login_author()
        for status, included, excluded in (
            (Post.Status.DRAFT, self.draft, self.post),
            (Post.Status.PUBLISHED, self.post, self.draft),
        ):
            with self.subTest(status=status):
                response = self.client.get(reverse("blog:dashboard"), {"status": status})
                self.assertContains(response, included.title)
                self.assertNotContains(response, excluded.title)
                self.assertEqual(response.context["total_count"], 2)

    def test_invalid_dashboard_status_does_not_break_page(self):
        self.login_author()
        response = self.client.get(reverse("blog:dashboard"), {"status": "unknown"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["page_obj"].paginator.count, 2)


class DiscoveryTests(BlogTestCase):
    def test_home_and_featured_story_use_newest_publication_first(self):
        Post.objects.filter(pk=self.post.pk).update(published_at=timezone.now() - timedelta(days=10))
        older = Post.objects.create(
            title="An older but newly entered article", content=ARTICLE_BODY,
            author=self.author, category=self.category, status=Post.Status.PUBLISHED,
            published_at=timezone.now() - timedelta(days=30),
        )
        newest = Post.objects.create(
            title="The latest published perspective", content=ARTICLE_BODY,
            author=self.author, category=self.category, status=Post.Status.PUBLISHED,
            published_at=timezone.now() - timedelta(days=1),
        )
        response = self.client.get(reverse("blog:home"))
        self.assertEqual(list(response.context["page_obj"]), [newest, self.post, older])
        self.assertEqual(response.context["featured_post"], newest)

    def test_search_matches_title_case_insensitively(self):
        response = self.client.get(reverse("blog:home"), {"q": "THOUGHTFUL"})
        self.assertEqual(response.context["page_obj"].paginator.count, 1)
        self.assertContains(response, self.post.title)

    def test_search_matches_content(self):
        response = self.client.get(reverse("blog:home"), {"q": "observation"})
        self.assertContains(response, self.post.title)
        self.assertNotContains(response, self.draft.title)

    def test_empty_search_does_not_hide_published_articles(self):
        response = self.client.get(reverse("blog:home"), {"q": "   "})
        self.assertEqual(response.context["page_obj"].paginator.count, 1)

    def test_search_no_match_has_empty_state(self):
        response = self.client.get(reverse("blog:home"), {"q": "no-results-here-xyz"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["page_obj"].paginator.count, 0)

    def test_category_filter_excludes_other_categories_and_drafts(self):
        post = Post.objects.create(
            title="A story from another category", content=ARTICLE_BODY,
            author=self.author, category=self.other_category, status=Post.Status.PUBLISHED,
        )
        response = self.client.get(reverse("blog:category", args=[self.category.slug]))
        self.assertContains(response, self.post.title)
        self.assertNotContains(response, post.title)
        self.assertNotContains(response, self.draft.title)

    def test_search_and_category_filters_intersect(self):
        response = self.client.get(
            reverse("blog:category", args=[self.other_category.slug]), {"q": "thoughtful"}
        )
        self.assertEqual(response.context["page_obj"].paginator.count, 0)

    def test_missing_category_is_404(self):
        response = self.client.get(reverse("blog:category", args=["not-a-category"]))
        self.assertEqual(response.status_code, 404)

    def test_five_posts_per_page_without_duplicates(self):
        for number in range(10):
            Post.objects.create(
                title=f"Pagination story {number}", content=ARTICLE_BODY,
                author=self.author, category=self.category, status=Post.Status.PUBLISHED,
            )
        with warnings.catch_warnings():
            warnings.simplefilter("error", UnorderedObjectListWarning)
            pages = [self.client.get(reverse("blog:home"), {"page": n}) for n in (1, 2, 3)]
        self.assertEqual([len(r.context["page_obj"]) for r in pages], [5, 5, 1])
        ids = [post.pk for response in pages for post in response.context["page_obj"]]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(len(ids), 11)

    def test_templates_show_exactly_five_distinct_stories_including_feature(self):
        for number in range(7):
            Post.objects.create(
                title=f"Rendered editorial story {number}", content=ARTICLE_BODY,
                author=self.author, category=self.category, status=Post.Status.PUBLISHED,
            )
        titles = set(Post.objects.filter(status=Post.Status.PUBLISHED).values_list("title", flat=True))
        for page_number, expected_count in ((1, 5), (2, 3)):
            with self.subTest(page=page_number):
                response = self.client.get(reverse("blog:home"), {"page": page_number})
                parser = StoryHeadingParser()
                parser.feed(response.content.decode())
                visible_titles = [heading for heading in parser.headings if heading in titles]
                self.assertEqual(len(visible_titles), expected_count)
                self.assertEqual(len(visible_titles), len(set(visible_titles)))
                self.assertEqual(visible_titles, [post.title for post in response.context["page_obj"]])

    def test_invalid_pagination_values_render_successfully(self):
        for value in ("abc", "0", "-1", "999999999"):
            with self.subTest(page=value):
                self.assertEqual(
                    self.client.get(reverse("blog:home"), {"page": value}).status_code, 200
                )

    def test_pagination_preserves_search_and_category(self):
        for number in range(7):
            Post.objects.create(
                title=f"Matching article {number}", content=ARTICLE_BODY,
                author=self.author, category=self.category, status=Post.Status.PUBLISHED,
            )
        url = reverse("blog:category", args=[self.category.slug])
        response = self.client.get(url, {"q": "Matching"})
        self.assertContains(response, "q=Matching")
        self.assertContains(response, "page=2")
        second = self.client.get(url, {"q": "Matching", "page": 2})
        self.assertEqual(second.context["page_obj"].paginator.count, 7)
        self.assertEqual(len(second.context["page_obj"]), 2)

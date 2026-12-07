from django.db import IntegrityError, transaction
from django.db.models.deletion import ProtectedError

from blog.forms import CommentForm, PostForm
from blog.models import Category, Comment, Post

from .base import ARTICLE_BODY, BlogTestCase


class ModelTests(BlogTestCase):
    def make_post(self, title, **changes):
        data = {
            "title": title, "content": ARTICLE_BODY, "author": self.author,
            "category": self.category, "status": Post.Status.DRAFT,
        }
        data.update(changes)
        return Post.objects.create(**data)

    def test_post_and_category_have_readable_string_representations(self):
        self.assertEqual(str(self.post), self.post.title)
        self.assertEqual(str(self.category), self.category.name)

    def test_slug_is_generated_and_stable_when_title_changes(self):
        post = self.make_post("A freshly drafted story")
        self.assertEqual(post.slug, "a-freshly-drafted-story")
        post.title = "An entirely different title"
        post.save()
        self.assertEqual(post.slug, "a-freshly-drafted-story")

    def test_duplicate_titles_receive_distinct_slugs(self):
        first = self.make_post("Repeated article title")
        second = self.make_post("Repeated article title")
        third = self.make_post("Repeated article title")
        self.assertEqual(len({first.slug, second.slug, third.slug}), 3)
        self.assertTrue(second.slug.startswith(first.slug))

    def test_duplicate_category_slug_bases_receive_unique_slugs(self):
        first = Category.objects.create(name="Ideas & Work")
        second = Category.objects.create(name="Ideas Work")
        self.assertNotEqual(first.slug, second.slug)

    def test_unicode_and_punctuation_titles_have_usable_unique_slugs(self):
        first = self.make_post("創造的な物語")
        second = self.make_post("創造的な物語")
        symbols = self.make_post("!!! ???")
        self.assertTrue(first.slug)
        self.assertTrue(symbols.slug)
        self.assertNotEqual(first.slug, second.slug)

    def test_slug_collision_with_numeric_suffix_is_resolved(self):
        posts = [self.make_post(title) for title in ("A duplicate title", "A duplicate title 2", "A duplicate title")]
        self.assertEqual(len({post.slug for post in posts}), 3)

    def test_database_enforces_unique_slug(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                self.make_post("A title with forced duplicate slug", slug=self.post.slug)

    def test_published_post_has_timestamp_and_draft_does_not(self):
        self.assertIsNotNone(self.post.published_at)
        self.assertIsNone(self.draft.published_at)

    def test_reading_time_is_at_least_one_minute(self):
        self.assertGreaterEqual(self.post.reading_time, 1)

    def test_long_article_reading_time_increases(self):
        post = self.make_post("A long thoughtful article", content="observation " * 1200)
        self.assertGreater(post.reading_time, self.post.reading_time)

    def test_comment_defaults_to_pending_moderation(self):
        comment = Comment.objects.create(post=self.post, author=self.other, body="A reader response.")
        self.assertFalse(comment.approved)

    def test_deleting_post_cascades_comments(self):
        Comment.objects.create(post=self.post, author=self.other, body="A response.")
        self.post.delete()
        self.assertEqual(Comment.objects.count(), 0)

    def test_category_in_use_is_protected_from_deletion(self):
        with self.assertRaises(ProtectedError):
            self.category.delete()


class FormTests(BlogTestCase):
    def test_valid_post_form(self):
        form = PostForm(data=self.post_data())
        self.assertTrue(form.is_valid(), form.errors)

    def test_post_form_excludes_sensitive_model_fields(self):
        fields = PostForm().fields
        for field in ("author", "slug", "published_at", "created_at", "updated_at"):
            self.assertNotIn(field, fields)

    def test_post_fields_strip_whitespace(self):
        form = PostForm(data=self.post_data(title="  A clean article title  ", content="  " + ARTICLE_BODY + "  "))
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.cleaned_data["title"], "A clean article title")
        self.assertEqual(form.cleaned_data["content"], ARTICLE_BODY)

    def test_comment_form_only_allows_body(self):
        self.assertEqual(set(CommentForm().fields), {"body"})

    def test_comment_strips_outer_whitespace(self):
        form = CommentForm(data={"body": "  A carefully written response.  "})
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.cleaned_data["body"], "A carefully written response.")

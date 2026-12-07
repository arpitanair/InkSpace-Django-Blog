from django.contrib import messages
from django.contrib.auth import get_user_model, login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView, LogoutView
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.views.decorators.http import require_http_methods, require_POST, require_safe

from .forms import CommentForm, LoginForm, PostForm, RegistrationForm
from .models import Category, Post


class InkSpaceLoginView(LoginView):
    template_name = "registration/login.html"
    authentication_form = LoginForm
    redirect_authenticated_user = True

    def form_valid(self, form):
        messages.success(self.request, "Welcome back. Your next story is waiting.")
        return super().form_valid(form)


class InkSpaceLogoutView(LogoutView):
    next_page = reverse_lazy("blog:home")

    def post(self, request, *args, **kwargs):
        response = super().post(request, *args, **kwargs)
        messages.success(request, "You have been signed out.")
        return response


@require_http_methods(["GET", "POST"])
def register(request):
    if request.user.is_authenticated:
        return redirect("blog:dashboard")
    form = RegistrationForm(request.POST if request.method == "POST" else None)
    if request.method == "POST":
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(request, "Welcome to InkSpace. Make yourself a little space to write.")
            return redirect("blog:dashboard")
        messages.error(request, "Please check the highlighted fields to create your account.")
    return render(request, "registration/register.html", {"form": form})


@require_safe
def home(request, slug=None):
    active_category = get_object_or_404(Category, slug=slug) if slug else None
    query = request.GET.get("q", "").strip()[:200]
    posts = Post.objects.published().select_related("author", "category").annotate(
        approved_comment_count=Count("comments", filter=Q(comments__approved=True))
    ).order_by("-published_at", "-created_at", "-pk")
    if active_category:
        posts = posts.filter(category=active_category)
    if query:
        posts = posts.filter(Q(title__icontains=query) | Q(content__icontains=query))
    paginator = Paginator(posts, 5)
    page_obj = paginator.get_page(request.GET.get("page"))
    featured_post = page_obj.object_list[0] if not active_category and not query and page_obj.number == 1 and page_obj.object_list else None
    context = {
        "posts": page_obj.object_list,
        "page_obj": page_obj,
        "paginator": paginator,
        "featured_post": featured_post,
        "query": query,
        "q": query,
        "active_category": active_category,
        "total_posts": paginator.count,
    }
    return render(request, "blog/home.html", context)


@require_safe
def author_detail(request, username):
    profile_author = get_object_or_404(get_user_model(), username=username)
    posts = profile_author.posts.published().select_related("author", "category").order_by("-published_at", "-created_at", "-pk")
    page_obj = Paginator(posts, 5).get_page(request.GET.get("page"))
    return render(request, "blog/author_detail.html", {
        "profile_author": profile_author,
        "posts": page_obj.object_list,
        "page_obj": page_obj,
        "total_posts": page_obj.paginator.count,
    })


def visible_post(request, slug):
    post = get_object_or_404(Post.objects.select_related("author", "category"), slug=slug)
    if not post.is_published and post.author_id != request.user.pk:
        raise Http404("This story is not available.")
    return post


@require_safe
def cover_image(request, path):
    """Serve uploaded covers through the same privacy boundary as their story."""
    post = get_object_or_404(Post.objects.select_related("author", "category"), cover_image=path)
    visible_post(request, post.slug)
    suffix = post.cover_image.name.rsplit(".", 1)[-1].lower()
    content_type = {"jpg": "image/jpeg", "jpeg": "image/jpeg", "png": "image/png", "webp": "image/webp"}.get(suffix)
    if content_type is None:
        raise Http404("This cover is not available.")
    try:
        source = post.cover_image.storage.open(post.cover_image.name, "rb")
    except OSError as exc:
        raise Http404("This cover is not available.") from exc
    response = FileResponse(source, content_type=content_type, as_attachment=False)
    # Once a story becomes private, earlier image responses must not stay public in caches.
    response["Cache-Control"] = "private, no-store"
    response["X-Content-Type-Options"] = "nosniff"
    return response


def owned_post(request, slug):
    post = visible_post(request, slug)
    if post.author_id != request.user.pk:
        raise PermissionDenied("Only the author can change this story.")
    return post


def detail_context(post, comment_form=None):
    return {
        "post": post,
        "comments": post.comments.filter(approved=True).select_related("author"),
        "comment_form": comment_form if comment_form is not None else CommentForm(),
        "related_posts": Post.objects.published().filter(category=post.category).exclude(pk=post.pk).select_related("author", "category")[:2],
    }


@require_safe
def post_detail(request, slug):
    return render(request, "blog/post_detail.html", detail_context(visible_post(request, slug)))


@login_required
@require_safe
def dashboard(request):
    all_posts = request.user.posts.select_related("category", "author").order_by("-updated_at", "-pk")
    counts = all_posts.aggregate(
        total_count=Count("pk"),
        published_count=Count("pk", filter=Q(status=Post.Status.PUBLISHED)),
        draft_count=Count("pk", filter=Q(status=Post.Status.DRAFT)),
    )
    status_filter = request.GET.get("status", "")
    if status_filter not in Post.Status.values:
        status_filter = ""
    filtered_posts = all_posts.filter(status=status_filter) if status_filter else all_posts
    page_obj = Paginator(filtered_posts, 5).get_page(request.GET.get("page"))
    return render(request, "blog/dashboard.html", {
        **counts, "posts": page_obj.object_list, "page_obj": page_obj, "status_filter": status_filter,
    })


@login_required
@require_http_methods(["GET", "POST"])
def post_create(request):
    form = PostForm(request.POST if request.method == "POST" else None, request.FILES if request.method == "POST" else None)
    if request.method == "POST":
        if form.is_valid():
            post = form.save(commit=False)
            post.author = request.user
            post.save()
            messages.success(request, "Your story is published. Welcome to the conversation." if post.status == Post.Status.PUBLISHED else "Draft saved. This story is visible only to you.")
            return redirect(post)
        messages.error(request, "Your story has not been saved. Please check the highlighted fields.")
    return render(request, "blog/post_form.html", {"form": form})


@login_required
@require_http_methods(["GET", "POST"])
def post_edit(request, slug):
    post = owned_post(request, slug)
    form = PostForm(request.POST if request.method == "POST" else None, request.FILES if request.method == "POST" else None, instance=post)
    if request.method == "POST":
        if form.is_valid():
            post = form.save()
            messages.success(request, "Your changes are saved." if post.status == Post.Status.PUBLISHED else "Draft updated. This story is visible only to you.")
            return redirect(post)
        messages.error(request, "Your changes have not been saved. Please check the highlighted fields.")
    return render(request, "blog/post_form.html", {"form": form, "post": post})


@login_required
@require_http_methods(["GET", "POST"])
def post_delete(request, slug):
    post = owned_post(request, slug)
    if request.method == "POST":
        post.delete()
        messages.success(request, "Your story has been deleted.")
        return redirect("blog:dashboard")
    return render(request, "blog/post_confirm_delete.html", {"post": post})


@login_required
@require_POST
def comment_create(request, slug):
    post = get_object_or_404(Post.objects.published().select_related("author", "category"), slug=slug)
    form = CommentForm(request.POST)
    if form.is_valid():
        comment = form.save(commit=False)
        comment.author = request.user
        comment.post = post
        comment.approved = False
        comment.save()
        messages.success(request, "Thank you for adding your voice. Your comment will appear after administrator approval.")
        return redirect(f"{post.get_absolute_url()}#comments")
    messages.error(request, "Your comment has not been submitted. Please check your response.")
    return render(request, "blog/post_detail.html", detail_context(post, form), status=400)

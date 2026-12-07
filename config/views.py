from django.shortcuts import render
from django.urls import reverse


def permission_denied(request, exception=None):
    return render(request, "403.html", status=403)


def csrf_failure(request, reason=""):
    recovery_url = request.path
    match = request.resolver_match
    if match and match.view_name == "blog:comment_create":
        recovery_url = reverse("blog:post_detail", kwargs={"slug": match.kwargs["slug"]}) + "#comments"
    elif match and match.view_name == "blog:logout":
        recovery_url = reverse("blog:home")
    return render(request, "403.html", {"csrf_failure": True, "csrf_recovery_url": recovery_url}, status=403)


def page_not_found(request, exception=None):
    return render(request, "404.html", status=404)


def server_error(request):
    # Avoid database-dependent context processors when the database is unavailable.
    from django.template.loader import get_template
    from django.http import HttpResponseServerError

    return HttpResponseServerError(get_template("500.html").render({}))

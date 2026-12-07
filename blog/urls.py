from django.urls import path

from . import views

app_name = "blog"

urlpatterns = [
    path("", views.home, name="home"),
    path("category/<slug:slug>/", views.home, name="category"),
    path("write/", views.post_create, name="post_create"),
    path("dashboard/", views.dashboard, name="dashboard"),
    path("author/<str:username>/", views.author_detail, name="author_detail"),
    path("media/<path:path>", views.cover_image, name="cover_image"),
    path("accounts/register/", views.register, name="register"),
    path("accounts/login/", views.InkSpaceLoginView.as_view(), name="login"),
    path("accounts/logout/", views.InkSpaceLogoutView.as_view(), name="logout"),
    path("post/<slug:slug>/edit/", views.post_edit, name="post_edit"),
    path("post/<slug:slug>/delete/", views.post_delete, name="post_delete"),
    path("post/<slug:slug>/comment/", views.comment_create, name="comment_create"),
    path("post/<slug:slug>/", views.post_detail, name="post_detail"),
]

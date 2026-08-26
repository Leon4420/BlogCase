"""Маршруты приложения."""

from django.urls import path

from . import views

urlpatterns = [
    path("", views.public_posts, name="public_posts"),
    path("register/", views.register, name="register"),
    path("feed/", views.feed, name="feed"),
    path("my-posts/", views.my_posts, name="my_posts"),
    path("users/", views.users, name="users"),
    path("users/<int:user_id>/subscribe/", views.toggle_subscription, name="toggle_subscription"),
    path("posts/new/", views.post_create, name="post_create"),
    path("posts/<int:pk>/", views.post_detail, name="post_detail"),
    path("posts/<int:pk>/edit/", views.post_update, name="post_update"),
    path("posts/<int:pk>/delete/", views.post_delete, name="post_delete"),
    path("posts/<int:pk>/request-access/", views.request_access, name="request_access"),
    path("access-requests/", views.access_requests, name="access_requests"),
    path("access-requests/<int:request_id>/<str:decision>/", views.decide_access, name="decide_access"),
]

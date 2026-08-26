"""Представления для учётных записей, лент, постов и подписок."""

from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.core.exceptions import PermissionDenied
from django.http import HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render

from .forms import CommentForm, PostForm, RegistrationForm
from .models import AccessRequest, Post, Subscription, Tag


def register(request):
    """Регистрирует и авторизует нового пользователя."""
    if request.user.is_authenticated:
        return redirect("feed")
    form = RegistrationForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        login(request, user)
        return redirect("feed")
    return render(request, "registration/register.html", {"form": form})


def _sort_posts(queryset, sort_key):
    """Применяет разрешённую сортировку к набору постов."""
    options = {
        "newest": "-created_at",
        "oldest": "created_at",
        "title": "title",
    }
    return queryset.order_by(options.get(sort_key, "-created_at"))


def _post_list_context(request, queryset, heading, my_posts):
    """Формирует общий контекст фильтрации и сортировки постов."""
    selected_tag = request.GET.get("tag", "").strip().lower()
    sort_key = request.GET.get("sort", "newest")
    if selected_tag:
        queryset = queryset.filter(tags__name=selected_tag)
    tags = Tag.objects.filter(posts__in=queryset).distinct()
    posts = list(_sort_posts(queryset.distinct(), sort_key))
    for post in posts:
        post.can_read = post.can_view(request.user)
    return {
        "posts": posts,
        "tags": tags,
        "selected_tag": selected_tag,
        "sort_key": sort_key,
        "heading": heading,
        "my_posts" : my_posts
    }


def public_posts(request):
    """Отображает все публичные посты."""
    posts = Post.objects.filter(visibility=Post.PUBLIC).select_related("author").prefetch_related("tags")
    return render(request, "blog/post_list.html", _post_list_context(request, posts, "Публичные посты", False))


@login_required
def feed(request):
    """Формирует ленту из постов авторов, на которых подписан пользователь."""
    author_ids = Subscription.objects.filter(follower=request.user).values_list("author_id", flat=True)
    posts = Post.objects.filter(author_id__in=author_ids).select_related("author").prefetch_related("tags")
    return render(request, "blog/post_list.html", _post_list_context(request, posts, "Лента подписок", False))


@login_required
def my_posts(request):
    """Отображает все посты текущего пользователя."""
    posts = Post.objects.filter(author=request.user).prefetch_related("tags")
    return render(request, "blog/post_list.html", _post_list_context(request, posts, "Мои посты", True))


def post_detail(request, pk):
    """Отображает пост или состояние запроса доступа и принимает комментарии."""
    post = get_object_or_404(Post.objects.select_related("author").prefetch_related("tags", "comments__author"), pk=pk)
    if not post.can_view(request.user):
        if not request.user.is_authenticated:
            return redirect(f"/accounts/login/?next={request.path}")
        access_request = AccessRequest.objects.filter(post=post, requester=request.user).first()
        return render(
            request,
            "blog/access_required.html",
            {"post": post, "access_request": access_request},
            status=403,
        )
    form = CommentForm(request.POST or None)
    if request.method == "POST":
        if not request.user.is_authenticated:
            return redirect(f"/accounts/login/?next={request.path}")
        if form.is_valid():
            comment = form.save(commit=False)
            comment.post = post
            comment.author = request.user
            comment.save()
            return redirect("post_detail", pk=post.pk)
    return render(request, "blog/post_detail.html", {"post": post, "form": form})


@login_required
def post_create(request):
    """Создаёт пост текущего пользователя."""
    form = PostForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        post = form.save(commit=False)
        post.author = request.user
        post.save()
        form.instance = post
        form.save()
        return redirect(post)
    return render(request, "blog/post_form.html", {"form": form, "heading": "Новый пост"})


@login_required
def post_update(request, pk):
    """Редактирует пост только при наличии прав владельца."""
    post = get_object_or_404(Post, pk=pk)
    if post.author != request.user:
        raise PermissionDenied
    form = PostForm(request.POST or None, instance=post)
    if request.method == "POST" and form.is_valid():
        return redirect(form.save())
    return render(request, "blog/post_form.html", {"form": form, "heading": "Редактирование поста"})


@login_required
def post_delete(request, pk):
    """Удаляет пост после подтверждения его владельцем."""
    post = get_object_or_404(Post, pk=pk)
    if post.author != request.user:
        raise PermissionDenied
    if request.method == "POST":
        post.delete()
        return redirect("my_posts")
    return render(request, "blog/post_confirm_delete.html", {"post": post})


@login_required
def users(request):
    """Выводит пользователей и отмечает действующие подписки."""
    people = User.objects.exclude(pk=request.user.pk).order_by("username")
    followed_ids = set(
        Subscription.objects.filter(follower=request.user).values_list("author_id", flat=True)
    )
    return render(request, "blog/users.html", {"people": people, "followed_ids": followed_ids})


@login_required
def toggle_subscription(request, user_id):
    """Создаёт или удаляет подписку на другого пользователя."""
    if request.method != "POST":
        return HttpResponseBadRequest("Требуется POST-запрос.")
    author = get_object_or_404(User, pk=user_id)
    if author == request.user:
        return HttpResponseBadRequest("Нельзя подписаться на самого себя.")
    relation, created = Subscription.objects.get_or_create(follower=request.user, author=author)
    if not created:
        relation.delete()
    return redirect("users")


@login_required
def request_access(request, pk):
    """Создаёт или повторно отправляет запрос доступа к закрытому посту."""
    if request.method != "POST":
        return HttpResponseBadRequest("Требуется POST-запрос.")
    post = get_object_or_404(Post, pk=pk, visibility=Post.REQUEST_ONLY)
    if post.author == request.user:
        return redirect(post)
    access_request, created = AccessRequest.objects.get_or_create(post=post, requester=request.user)
    if not created and access_request.status == AccessRequest.DENIED:
        access_request.status = AccessRequest.PENDING
        access_request.save(update_fields=["status"])
    messages.success(request, "Запрос на доступ отправлен.")
    return redirect("post_detail", pk=post.pk)


@login_required
def access_requests(request):
    """Выводит запросы доступа к постам текущего пользователя."""
    requests = AccessRequest.objects.filter(post__author=request.user).select_related("post", "requester")
    return render(request, "blog/access_requests.html", {"access_requests": requests})


@login_required
def decide_access(request, request_id, decision):
    """Одобряет или отклоняет запрос от имени автора поста."""
    if request.method != "POST" or decision not in {AccessRequest.APPROVED, AccessRequest.DENIED}:
        return HttpResponseBadRequest("Некорректное решение.")
    access_request = get_object_or_404(AccessRequest, pk=request_id, post__author=request.user)
    access_request.status = decision
    access_request.save(update_fields=["status"])
    return redirect("access_requests")

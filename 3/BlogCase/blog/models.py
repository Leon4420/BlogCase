"""Модели постов, подписок, запросов доступа и комментариев."""

from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.db import models
from django.urls import reverse


class Tag(models.Model):
    """Представляет повторно используемый тег поста."""

    name = models.CharField(max_length=40, unique=True)

    class Meta:
        """Задаёт сортировку тегов по алфавиту."""

        ordering = ["name"]

    def __str__(self):
        """Возвращает название тега."""
        return self.name


class Post(models.Model):
    """Представляет публичный или закрытый пост блога."""

    PUBLIC = "public"
    REQUEST_ONLY = "request"
    VISIBILITY_CHOICES = [
        (PUBLIC, "Публичный"),
        (REQUEST_ONLY, "Только по запросу"),
    ]

    author = models.ForeignKey(User, on_delete=models.CASCADE, related_name="posts")
    title = models.CharField(max_length=160)
    body = models.TextField()
    visibility = models.CharField(max_length=10, choices=VISIBILITY_CHOICES, default=PUBLIC)
    tags = models.ManyToManyField(Tag, blank=True, related_name="posts")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        """Задаёт вывод новых постов первыми."""

        ordering = ["-created_at"]

    def __str__(self):
        """Возвращает заголовок поста."""
        return self.title

    def get_absolute_url(self):
        """Возвращает URL-адрес страницы поста."""
        return reverse("post_detail", args=[self.pk])

    def can_view(self, user):
        """Проверяет право пользователя на чтение полного текста поста."""
        if self.visibility == self.PUBLIC:
            return True
        if not user.is_authenticated:
            return False
        if user == self.author:
            return True
        return self.access_requests.filter(requester=user, status=AccessRequest.APPROVED).exists()


class Subscription(models.Model):
    """Представляет направленную связь между подписчиком и автором."""

    follower = models.ForeignKey(User, on_delete=models.CASCADE, related_name="subscriptions")
    author = models.ForeignKey(User, on_delete=models.CASCADE, related_name="followers")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        """Запрещает создание повторяющихся подписок."""

        constraints = [
            models.UniqueConstraint(fields=["follower", "author"], name="unique_subscription")
        ]

    def clean(self):
        """Запрещает пользователю подписываться на самого себя."""
        if self.follower_id == self.author_id:
            raise ValidationError("Нельзя подписаться на самого себя.")

    def save(self, *args, **kwargs):
        """Проверяет корректность подписки перед сохранением."""
        self.full_clean()
        return super().save(*args, **kwargs)

    def __str__(self):
        """Возвращает текстовое представление подписки."""
        return f"{self.follower} -> {self.author}"


class AccessRequest(models.Model):
    """Представляет запрос доступа к закрытому посту."""

    PENDING = "pending"
    APPROVED = "approved"
    DENIED = "denied"
    STATUS_CHOICES = [
        (PENDING, "Ожидает"),
        (APPROVED, "Одобрена"),
        (DENIED, "Отклонена"),
    ]

    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name="access_requests")
    requester = models.ForeignKey(User, on_delete=models.CASCADE, related_name="post_access_requests")
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default=PENDING)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        """Запрещает повторы и выводит новые запросы первыми."""

        constraints = [
            models.UniqueConstraint(fields=["post", "requester"], name="unique_access_request")
        ]
        ordering = ["-created_at"]

    def __str__(self):
        """Возвращает текстовое описание запроса."""
        return f"{self.requester}: {self.post} ({self.status})"


class Comment(models.Model):
    """Представляет комментарий к доступному посту."""

    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name="comments")
    author = models.ForeignKey(User, on_delete=models.CASCADE, related_name="comments")
    text = models.TextField(max_length=1000)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        """Задаёт хронологический порядок комментариев."""

        ordering = ["created_at"]

    def __str__(self):
        """Возвращает краткое описание комментария."""
        return f"{self.author}: {self.text[:40]}"

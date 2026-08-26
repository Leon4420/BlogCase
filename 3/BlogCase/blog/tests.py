"""Автоматические тесты основных сценариев блога."""

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from .models import AccessRequest, Comment, Post, Subscription, Tag


class BlogTests(TestCase):
    """Проверяет права доступа и пользовательские операции."""

    def setUp(self):
        """Создаёт пользователей и посты для выполнения тестов."""
        self.alice = User.objects.create_user("alice", password="StrongPass123")
        self.bob = User.objects.create_user("bob", password="StrongPass123")
        self.carol = User.objects.create_user("carol", password="StrongPass123")
        self.public_post = Post.objects.create(
            author=self.bob,
            title="Открытая публикация",
            body="Доступна всем пользователям.",
            visibility=Post.PUBLIC,
        )
        self.hidden_post = Post.objects.create(
            author=self.bob,
            title="Закрытая публикация",
            body="Доступна после одобрения.",
            visibility=Post.REQUEST_ONLY,
        )

    def test_public_post_is_available_without_login(self):
        """Проверяет доступ гостя к публичному посту."""
        response = self.client.get(reverse("post_detail", args=[self.public_post.pk]))
        self.assertEqual(response.status_code, 200)

    def test_hidden_post_redirects_anonymous_user(self):
        """Проверяет требование входа перед запросом закрытого поста."""
        response = self.client.get(reverse("post_detail", args=[self.hidden_post.pk]))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("login"), response.url)

    def test_access_request_and_approval(self):
        """Проверяет одобрение автором доступа к закрытому посту."""
        self.client.login(username="alice", password="StrongPass123")
        response = self.client.post(reverse("request_access", args=[self.hidden_post.pk]))
        self.assertEqual(response.status_code, 302)
        access_request = AccessRequest.objects.get(post=self.hidden_post, requester=self.alice)
        self.assertEqual(access_request.status, AccessRequest.PENDING)

        self.client.login(username="bob", password="StrongPass123")
        self.client.post(reverse("decide_access", args=[access_request.pk, AccessRequest.APPROVED]))
        access_request.refresh_from_db()
        self.assertEqual(access_request.status, AccessRequest.APPROVED)

        self.client.login(username="alice", password="StrongPass123")
        response = self.client.get(reverse("post_detail", args=[self.hidden_post.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Доступна после одобрения")

    def test_feed_uses_subscriptions(self):
        """Проверяет формирование ленты по подпискам пользователя."""
        Post.objects.create(author=self.carol, title="Другой автор", body="Текст")
        Subscription.objects.create(follower=self.alice, author=self.bob)
        self.client.login(username="alice", password="StrongPass123")
        response = self.client.get(reverse("feed"))
        self.assertContains(response, self.public_post.title)
        self.assertContains(response, self.hidden_post.title)
        self.assertContains(response, "Содержимое доступно по запросу")
        self.assertNotContains(response, self.hidden_post.body)
        self.assertNotContains(response, "Другой автор")

    def test_create_post_with_normalized_tags(self):
        """Проверяет создание поста и нормализацию тегов."""
        self.client.login(username="alice", password="StrongPass123")
        response = self.client.post(
            reverse("post_create"),
            {
                "title": "Новая заметка",
                "body": "Содержимое заметки",
                "visibility": Post.PUBLIC,
                "tags_text": "Django, python, django",
            },
        )
        post = Post.objects.get(title="Новая заметка")
        self.assertRedirects(response, post.get_absolute_url())
        self.assertEqual(list(post.tags.values_list("name", flat=True)), ["django", "python"])

    def test_filter_and_sort_posts(self):
        """Проверяет фильтрацию по тегу и сортировку по заголовку."""
        tag = Tag.objects.create(name="django")
        self.public_post.tags.add(tag)
        Post.objects.create(author=self.carol, title="Альфа", body="Без тега")
        response = self.client.get(reverse("public_posts"), {"tag": "django", "sort": "title"})
        self.assertContains(response, self.public_post.title)
        self.assertNotContains(response, "Альфа")

    def test_comment_on_visible_post(self):
        """Проверяет добавление комментария к доступному посту."""
        self.client.login(username="alice", password="StrongPass123")
        self.client.post(reverse("post_detail", args=[self.public_post.pk]), {"text": "Полезная запись"})
        self.assertTrue(Comment.objects.filter(post=self.public_post, author=self.alice).exists())

    def test_non_owner_cannot_edit_or_delete(self):
        """Проверяет запрет изменения и удаления чужого поста."""
        self.client.login(username="alice", password="StrongPass123")
        edit_response = self.client.get(reverse("post_update", args=[self.public_post.pk]))
        delete_response = self.client.post(reverse("post_delete", args=[self.public_post.pk]))
        self.assertEqual(edit_response.status_code, 403)
        self.assertEqual(delete_response.status_code, 403)
        self.assertTrue(Post.objects.filter(pk=self.public_post.pk).exists())

    def test_owner_can_update_and_delete(self):
        """Проверяет изменение и удаление поста его владельцем."""
        self.client.login(username="bob", password="StrongPass123")
        self.client.post(
            reverse("post_update", args=[self.public_post.pk]),
            {
                "title": "Изменённый заголовок",
                "body": self.public_post.body,
                "visibility": Post.PUBLIC,
                "tags_text": "",
            },
        )
        self.public_post.refresh_from_db()
        self.assertEqual(self.public_post.title, "Изменённый заголовок")
        self.client.post(reverse("post_delete", args=[self.public_post.pk]))
        self.assertFalse(Post.objects.filter(pk=self.public_post.pk).exists())

    def test_subscription_toggle(self):
        """Проверяет создание и удаление подписки одним маршрутом."""
        self.client.login(username="alice", password="StrongPass123")
        url = reverse("toggle_subscription", args=[self.bob.pk])
        self.client.post(url)
        self.assertTrue(Subscription.objects.filter(follower=self.alice, author=self.bob).exists())
        self.client.post(url)
        self.assertFalse(Subscription.objects.filter(follower=self.alice, author=self.bob).exists())

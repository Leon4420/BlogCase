"""Конфигурация приложения."""

from django.apps import AppConfig


class BlogConfig(AppConfig):
    """Определяет параметры приложения блога."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "blog"

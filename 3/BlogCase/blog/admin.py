"""Регистрация моделей блога в административной панели."""

from django.contrib import admin

from .models import AccessRequest, Comment, Post, Subscription, Tag

admin.site.register([Post, Tag, Subscription, AccessRequest, Comment])

"""Формы приложения блога."""

from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User

from .models import Comment, Post, Tag


class RegistrationForm(UserCreationForm):
    """Создаёт пользователя с обязательным адресом электронной почты."""

    email = forms.EmailField(label="Электронная почта", required=True)

    class Meta(UserCreationForm.Meta):
        """Определяет поля формы регистрации."""

        model = User
        fields = ("username", "email", "password1", "password2")


class PostForm(forms.ModelForm):
    """Создаёт или редактирует пост и нормализует перечисленные теги."""

    tags_text = forms.CharField(
        label="Теги",
        required=False,
        help_text="Введите теги через запятую.",
    )

    class Meta:
        """Определяет редактируемые поля поста."""

        model = Post
        fields = ("title", "body", "visibility")
        labels = {
            "title": "Заголовок",
            "body": "Текст",
            "visibility": "Видимость",
        }
        widgets = {"body": forms.Textarea(attrs={"rows": 10})}

    def __init__(self, *args, **kwargs):
        """Заполняет строку тегов при редактировании существующего поста."""
        super().__init__(*args, **kwargs)
        if self.instance.pk:
            self.fields["tags_text"].initial = ", ".join(
                self.instance.tags.values_list("name", flat=True)
            )

    def save(self, commit=True):
        """Сохраняет пост и синхронизирует связанные с ним теги."""
        post = super().save(commit=commit)
        if commit:
            names = {
                item.strip().lower()
                for item in self.cleaned_data.get("tags_text", "").split(",")
                if item.strip()
            }
            tags = [Tag.objects.get_or_create(name=name[:40])[0] for name in sorted(names)]
            post.tags.set(tags)
        return post


class CommentForm(forms.ModelForm):
    """Добавляет комментарий к доступному посту."""

    class Meta:
        """Определяет поле ввода комментария."""

        model = Comment
        fields = ("text",)
        labels = {"text": "Комментарий"}
        widgets = {"text": forms.Textarea(attrs={"rows": 3})}

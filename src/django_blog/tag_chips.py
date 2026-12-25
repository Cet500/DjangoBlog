"""Виджет тегов для админки: Select2-чипы + автодополнение."""

from typing import cast

from django import forms
from django.conf import settings
from django.contrib.admin.views.decorators import staff_member_required
from django.core.paginator import EmptyPage, PageNotAnInteger, Paginator
from django.http import HttpRequest, JsonResponse
from django.urls import reverse_lazy
from django.utils.translation import gettext_lazy as _
from taggit.models import Tag
from taggit.utils import parse_tags

from .conf import option


class TagChipsWidget(forms.SelectMultiple):
    """Мульти-select → Select2 (tags + ajax)."""

    def __init__(self, attrs=None):
        default = {
            "class": "tag-chips-select",
            "data-placeholder": "Начните ввод тега…"
            if settings.LANGUAGE_CODE.startswith("ru")
            else "Type a tag…",
            "data-autocomplete-url": reverse_lazy(
                option("TAG_AUTOCOMPLETE_URL", "admin:article_tag_chips")
            ),
        }
        if attrs:
            cls = attrs.get("class", "")
            merged = {**default, **attrs}
            merged["class"] = f"{default['class']} {cls}".strip()
            attrs = merged
        else:
            attrs = default
        super().__init__(attrs)

    def format_value(self, value):
        if value is None or value == "":
            return []
        if isinstance(value, str):
            return parse_tags(value)
        if hasattr(value, "all"):
            return [t.name for t in value.all()]
        out: list[str] = []
        for item in value:
            if hasattr(item, "name"):
                out.append(item.name)
            else:
                name = str(item).strip()
                if name:
                    out.append(name)
        return out

    def optgroups(self, name, value, attrs=None):
        selected = self.format_value(value)
        self.choices = [(tag_name, tag_name) for tag_name in selected]
        return super().optgroups(name, selected, attrs)

    @property
    def media(self):
        extra = "" if settings.DEBUG else ".min"
        return forms.Media(
            css={
                "screen": (
                    "admin/css/vendor/select2/select2%s.css" % extra,
                    "admin/css/autocomplete.css",
                    "django_blog/tag_chips.css",
                ),
            },
            js=(
                "admin/js/vendor/jquery/jquery%s.js" % extra,
                "admin/js/vendor/select2/select2.full%s.js" % extra,
                "admin/js/jquery.init.js",
                "django_blog/admin_tag_chips.js",
            ),
        )


class TagChipsField(forms.Field):
    """Как taggit.TagField, но value — список имён из SelectMultiple."""

    widget = TagChipsWidget
    default_error_messages = {
        "invalid": _("Please provide a comma-separated list of tags."),
    }

    def __init__(self, *, required=False, **kwargs):
        kwargs.setdefault(
            "help_text",
            "Выберите тег из подсказок или введите новый и нажмите Enter."
            if settings.LANGUAGE_CODE.startswith("ru")
            else "Choose a suggestion or type a tag and press Enter.",
        )
        super().__init__(required=required, **kwargs)

    def to_python(self, value):
        if value in self.empty_values:
            return []
        if isinstance(value, str):
            try:
                return parse_tags(value)
            except ValueError as exc:
                raise forms.ValidationError(self.error_messages["invalid"]) from exc
        names: list[str] = []
        seen: set[str] = set()
        for item in value:
            name = str(item).strip()
            if not name:
                continue
            key = name.casefold()
            if key in seen:
                continue
            seen.add(key)
            names.append(name)
        return names

    def prepare_value(self, value):
        return cast(TagChipsWidget, self.widget).format_value(value)

    def has_changed(self, initial, data):
        if self.disabled:
            return False
        try:
            data_value = self.to_python(data)
        except forms.ValidationError:
            return True
        if not initial:
            initial_names: list[str] = []
        elif hasattr(initial, "all"):
            initial_names = [t.name for t in initial.all()]
        else:
            initial_names = list(self.to_python(initial))
        return sorted(initial_names) != sorted(data_value)


@staff_member_required
def tag_chips_autocomplete(request: HttpRequest) -> JsonResponse:
    """JSON для Select2: существующие Tag по подстроке имени."""
    term = (request.GET.get("q") or request.GET.get("term") or "").strip()
    qs = Tag.objects.order_by("name")
    if term:
        qs = qs.filter(name__icontains=term)

    paginator = Paginator(qs, 20)
    page_raw = request.GET.get("page") or 1
    try:
        page_obj = paginator.page(page_raw)
    except PageNotAnInteger:
        page_obj = paginator.page(1)
    except EmptyPage:
        page_obj = paginator.page(paginator.num_pages or 1)

    return JsonResponse(
        {
            "results": [{"id": t.name, "text": t.name} for t in page_obj.object_list],
            "pagination": {"more": page_obj.has_next()},
        }
    )


class TagChipsAdminMixin:
    def get_urls(self):
        from django.urls import path

        return [
            path(
                "tag-suggestions/", self.admin_site.admin_view(self.suggest_tags), name="article_tag_chips"
            ),
            *super().get_urls(),
        ]

    def suggest_tags(self, request):
        from django.core.exceptions import PermissionDenied

        if not (self.has_view_or_change_permission(request) or self.has_add_permission(request)):
            raise PermissionDenied
        return tag_chips_autocomplete(request)

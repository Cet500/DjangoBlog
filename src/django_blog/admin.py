from django import forms
from django.contrib import admin
from django.forms.models import BaseInlineFormSet

from .authoring import validate_body
from .conf import option, related_limit, topic_limit
from .models import (
    Article,
    ArticleCategory,
    ArticleImage,
    Category,
    Comment,
    RelatedArticle,
    Tag,
)
from .product_admin import ProductEditorMixin


class ArticleForm(forms.ModelForm):
    class Meta:
        model = Article
        fields = "__all__"

    def clean_rich_content(self):
        value = self.cleaned_data["rich_content"]
        validate_body(value)
        return value

    def clean(self):
        data = super().clean()
        if data.get("is_published") and data.get("publish_at"):
            self.add_error("publish_at", "Clear the scheduled date to publish immediately.")
        return data


class ImageFormSet(BaseInlineFormSet):
    def clean(self):
        super().clean()
        if any(self.errors):
            return
        positions = {
            form.cleaned_data["position"]
            for form in self.forms
            if form.cleaned_data.get("image") and not form.cleaned_data.get("DELETE")
        }
        validate_body(self.instance.rich_content, positions=positions)


class ImageInline(admin.TabularInline):
    model = ArticleImage
    formset = ImageFormSet
    extra = 0


class LimitedInline(admin.TabularInline):
    extra = 0

    def get_formset(self, request, obj=None, **kwargs):
        return super().get_formset(request, obj, validate_max=True, **kwargs)


class CategoryInline(LimitedInline):
    model = ArticleCategory
    autocomplete_fields = ["category"]

    def get_max_num(self, request, obj=None, **kwargs):
        return topic_limit()


class RelatedInline(LimitedInline):
    model = RelatedArticle
    fk_name = "article"
    autocomplete_fields = ["target"]

    def get_max_num(self, request, obj=None, **kwargs):
        return related_limit()


@admin.register(Article)
class ArticleAdmin(ProductEditorMixin, admin.ModelAdmin):
    form = ArticleForm
    list_display = [
        "title",
        "author",
        "is_shown",
        "is_internal",
        "is_published",
        "publish_at",
        "published_at",
    ]
    list_filter = ["is_shown", "is_internal", "is_published", "categories"]
    list_select_related = ["author"]
    search_fields = ["title", "slug", "short_text"]
    raw_id_fields = ["author"]
    autocomplete_fields = ["tags"]
    readonly_fields = ["reading_time", "created_at", "updated_at"]
    inlines = [ImageInline, CategoryInline, RelatedInline]
    fieldsets = [
        (None, {"fields": ("title", "slug", "author", "short_text", "rich_content", "tags")}),
        (
            "Publication",
            {"fields": ("is_shown", "is_internal", "is_published", "publish_at", "published_at")},
        ),
        (
            "Media and search",
            {
                "fields": (
                    "cover",
                    "hero_image",
                    "seo_title",
                    "seo_description",
                    "seo_keywords",
                    "seo_og_image",
                )
            },
        ),
        ("Record", {"fields": ("reading_time", "created_at", "updated_at")}),
    ]

    def get_changeform_initial_data(self, request):
        initial = super().get_changeform_initial_data(request)
        initial.setdefault("author", request.user.pk)
        return initial

    @property
    def media(self):
        media = super().media
        if not option("EDITOR_JS"):
            return media
        return media + forms.Media(
            css={"all": option("EDITOR_CSS", [])},
            js=[*option("EDITOR_JS"), "django_blog/sceditor_init.js", "django_blog/editor_start.js"],
        )


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ["title", "slug", "is_active", "is_internal"]
    list_filter = ["is_active", "is_internal"]
    search_fields = ["title", "slug"]


@admin.register(Tag)
class TagAdmin(admin.ModelAdmin):
    search_fields = ["name", "slug"]


@admin.register(Comment)
class CommentAdmin(admin.ModelAdmin):
    list_display = ["__str__", "article", "user", "created_at", "is_hidden"]
    list_select_related = ["article", "user"]
    list_filter = ["is_hidden"]
    search_fields = ["name", "content"]
    raw_id_fields = ["user", "article"]

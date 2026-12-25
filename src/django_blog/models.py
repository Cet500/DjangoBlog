"""Portable blog schema. The integration app uses the host's existing tables instead."""

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models, router, transaction
from django.urls import reverse
from django.utils.text import slugify

from .conf import related_limit, topic_limit
from .lifecycle import ArticleLifecycle
from .visibility import ArticleQuerySet, can_view_internal


class Category(models.Model):
    title = models.CharField(max_length=255)
    slug = models.SlugField(max_length=255, unique=True, allow_unicode=True)
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    is_internal = models.BooleanField(default=False)

    class Meta:
        ordering = ["title", "pk"]
        verbose_name_plural = "categories"

    def __str__(self):
        return self.title

    @classmethod
    def visible_to(cls, user):
        qs = cls.objects.filter(is_active=True)
        return qs if can_view_internal(user) else qs.filter(is_internal=False)

    def get_absolute_url(self):
        return reverse("django_blog:category", kwargs={"slug": self.slug})


class Tag(models.Model):
    name = models.CharField(max_length=255, unique=True)
    slug = models.SlugField(max_length=255, unique=True, allow_unicode=True)

    class Meta:
        ordering = ["name", "pk"]

    def __str__(self):
        return self.name

    def get_absolute_url(self):
        return reverse("django_blog:tag", kwargs={"slug": self.slug})


class Article(ArticleLifecycle):
    title = models.CharField(max_length=255, unique=True)
    slug = models.SlugField(max_length=255, unique=True, allow_unicode=True, blank=True)
    short_text = models.TextField(blank=True)
    rich_content = models.TextField(blank=True)
    toc_json = models.JSONField(default=list, editable=False)
    reading_time = models.PositiveIntegerField(default=0, editable=False)
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="django_blog_articles"
    )
    cover = models.ImageField(upload_to="blog/covers/%Y/%m", max_length=512, blank=True)
    hero_image = models.ImageField(upload_to="blog/hero/%Y/%m", max_length=512, blank=True)
    seo_title = models.CharField(max_length=255, blank=True)
    seo_description = models.TextField(blank=True)
    seo_keywords = models.TextField(blank=True)
    seo_og_image = models.ImageField(upload_to="blog/social/%Y/%m", max_length=512, blank=True)
    categories = models.ManyToManyField(
        Category, through="ArticleCategory", related_name="articles", blank=True
    )
    tags = models.ManyToManyField(Tag, related_name="articles", blank=True)
    related = models.ManyToManyField(
        "self", symmetrical=False, through="RelatedArticle", blank=True, related_name="referenced_by"
    )
    is_shown = models.BooleanField(default=True)
    is_internal = models.BooleanField(default=False)
    is_published = models.BooleanField(default=False)
    published_at = models.DateTimeField(blank=True, null=True)
    publish_at = models.DateTimeField(
        blank=True, null=True, db_index=True, help_text="A scheduled article becomes public at this time."
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    objects = ArticleQuerySet.as_manager()

    class Meta:
        ordering = ["-published_at", "-pk"]
        indexes = [models.Index(fields=["is_published", "published_at", "id"], name="blog_public_time_idx")]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(is_published=False) | models.Q(publish_at__isnull=True),
                name="blog_no_double_publication",
            ),
        ]

    def __str__(self):
        return self.title

    def _ensure_slug(self):
        if not self.slug:
            self.slug = slugify(self.title, allow_unicode=True)[:255]
            if not self.slug:
                raise ValidationError({"slug": "Provide a slug for this title."})

    def clean(self):
        super().clean()
        # Model forms check uniqueness after clean(), before the database write.
        self._ensure_slug()

    def save(self, *args, **kwargs):
        self._ensure_slug()
        return super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse("django_blog:detail", kwargs={"slug": self.slug})

    def visible_categories(self, user=None):
        return (
            Category.visible_to(user)
            .filter(articles=self)
            .order_by("articlecategory__position", "articlecategory__pk")
        )

    def primary_category(self, user=None, selected=None):
        categories = self.visible_categories(user)
        if selected and categories.filter(pk=selected.pk).exists():
            return selected
        return categories.first()

    @transaction.atomic
    def set_categories(self, categories):
        ids = list(dict.fromkeys(category.pk for category in categories))
        if None in ids or len(ids) > topic_limit():
            raise ValidationError(f"Select up to {topic_limit()} saved categories.")
        Article.objects.select_for_update().get(pk=self.pk)
        self.category_links.all().delete()
        ArticleCategory.objects.bulk_create(
            [ArticleCategory(article=self, category_id=pk, position=i) for i, pk in enumerate(ids)]
        )
        if hasattr(self, "_prefetched_objects_cache"):
            self._prefetched_objects_cache.pop("categories", None)
            self._prefetched_objects_cache.pop("category_links", None)


class OrderedLink(models.Model):
    """Enforce limits for direct through-model saves as well as M2M managers."""

    position = models.PositiveIntegerField(default=0)

    class Meta:
        abstract = True
        ordering = ["position", "pk"]

    def save(self, *args, **kwargs):
        database = kwargs.get("using") or router.db_for_write(type(self), instance=self)
        with transaction.atomic(using=database):
            Article.objects.using(database).select_for_update().get(pk=self.article_id)
            links = (
                type(self).objects.using(database).filter(article_id=self.article_id).exclude(pk=self.pk)
            )
            if links.count() >= self.limit():
                raise ValidationError("Too many links on this article.")
            self.clean()
            super().save(*args, **kwargs)


class ArticleCategory(OrderedLink):
    article = models.ForeignKey(Article, related_name="category_links", on_delete=models.CASCADE)
    category = models.ForeignKey(Category, on_delete=models.CASCADE)
    limit = staticmethod(topic_limit)

    class Meta(OrderedLink.Meta):
        constraints = [
            models.UniqueConstraint(fields=["article", "category"], name="blog_one_category_link")
        ]


class RelatedArticle(OrderedLink):
    article = models.ForeignKey(Article, related_name="outgoing_links", on_delete=models.CASCADE)
    target = models.ForeignKey(Article, related_name="incoming_links", on_delete=models.CASCADE)
    limit = staticmethod(related_limit)

    class Meta(OrderedLink.Meta):
        constraints = [
            models.UniqueConstraint(fields=["article", "target"], name="blog_one_related_link"),
            models.CheckConstraint(
                condition=~models.Q(article=models.F("target")), name="blog_no_self_link"
            ),
        ]

    def clean(self):
        if self.article_id and self.article_id == self.target_id:
            raise ValidationError("An article cannot link to itself.")


class ArticleImage(models.Model):
    article = models.ForeignKey(Article, related_name="inline_images", on_delete=models.CASCADE)
    position = models.PositiveSmallIntegerField(validators=[MinValueValidator(1)])
    image = models.ImageField(upload_to="blog/inline/%Y/%m", max_length=512)
    alt_text = models.CharField(max_length=512, blank=True)
    caption = models.TextField(blank=True)

    class Meta:
        ordering = ["position"]
        constraints = [
            models.UniqueConstraint(fields=["article", "position"], name="blog_one_image_position"),
            models.CheckConstraint(condition=models.Q(position__gt=0), name="blog_positive_image_position"),
        ]


class Comment(models.Model):
    article = models.ForeignKey(Article, related_name="comments", on_delete=models.CASCADE)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="django_blog_comments",
    )
    name = models.CharField(max_length=255, blank=True)
    content = models.TextField()
    is_hidden = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["created_at", "pk"]

    def __str__(self):
        return self.content[:60]


class PublicationReceipt(models.Model):
    """Deduplicate a client's create requests without retaining input documents."""

    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    key = models.UUIDField()
    fingerprint = models.CharField(max_length=64)
    response = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["actor", "key"], name="blog_actor_publication_key")]

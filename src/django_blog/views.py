from django.core.paginator import Paginator
from django.db.models import Prefetch
from django.shortcuts import get_object_or_404, render
from django.urls import reverse
from django.utils.html import escape
from django.views.decorators.http import require_safe
from django.views.decorators.vary import vary_on_cookie

from .article_feed import ArticleFeed
from .article_views import with_view_counts
from .chronology import (
    NEWEST,
    OLDEST,
    POPULAR,
    by_popularity,
    list_sort,
    neighbors,
    ordered,
)
from .conf import configured, option, related_limit
from .content.toc import toc_label_html
from .models import Article, ArticleCategory, Category, Tag
from .visibility import can_view_internal


def journal():
    return {"title": option("TITLE", "Journal"), "description": option("DESCRIPTION", "")}


def attach_counts(articles, source):
    return with_view_counts(
        articles,
        article_path=lambda slug: reverse("django_blog:detail", kwargs={"slug": slug}),
        fetch_hits=source,
    )


@require_safe
@vary_on_cookie
def index(request, slug=None, *, filter_by=None):
    posts = (
        Article.objects.visible_to(request.user)
        .exclude(slug="")
        .select_related("author")
        .defer("rich_content", "toc_json")
    )
    categories = Category.visible_to(request.user)
    selected = tag = None
    if filter_by == "category":
        selected = get_object_or_404(categories, slug=slug)
        posts = posts.filter(categories=selected)
    if filter_by == "tag":
        tag = get_object_or_404(Tag.objects.filter(articles__in=posts).distinct(), slug=slug)
        posts = posts.filter(tags=tag)
    links = ArticleCategory.objects.filter(category__in=categories).select_related("category")
    posts = posts.prefetch_related(Prefetch("category_links", queryset=links, to_attr="available_links"))
    counts = configured("FETCH_HITS")
    sort = list_sort(request)
    if sort == POPULAR and not counts:
        sort = NEWEST
    items = (
        by_popularity(posts, lambda qs: attach_counts(qs, counts))
        if sort == POPULAR
        else ordered(posts, sort)
    )
    page = Paginator(items, option("PAGE_SIZE", 10)).get_page(request.GET.get("page"))
    if counts and sort != POPULAR:
        page.object_list = attach_counts(page.object_list, counts)
    for post in page:
        post.card_category = selected or (
            post.available_links[0].category if post.available_links else None
        )
    response = render(
        request,
        "django_blog/list.html",
        {
            "journal": journal(),
            "page_obj": page,
            "categories": categories,
            "category": selected,
            "tag": tag,
            "sort": sort,
            "oldest": OLDEST,
            "newest": NEWEST,
            "show_popular": bool(counts),
        },
    )
    if can_view_internal(request.user):
        response.headers["Cache-Control"] = "private, no-store"
    return response


@require_safe
@vary_on_cookie
def detail(request, slug):
    article = get_object_or_404(
        Article.objects.visible_to(request.user).select_related("author"), slug=slug
    )
    public = Article.objects.published()
    older, newer = neighbors(public, article)
    related = public.filter(incoming_links__article=article).order_by(
        "incoming_links__position", "incoming_links__pk"
    )[: related_limit()]
    comments = (
        article.comments.filter(is_hidden=False).select_related("user") if option("COMMENTS", False) else ()
    )
    counts = configured("FETCH_HITS")
    if counts:
        attach_counts([article], counts)
    response = render(
        request,
        "django_blog/detail.html",
        {
            "journal": journal(),
            "article": article,
            "body": article.rich_content_html,
            "contents": [{**item, "label": toc_label_html(item["text"])} for item in article.toc_json],
            "categories": article.visible_categories(request.user),
            "tags": article.tags.all(),
            "comments": comments,
            "older": older,
            "newer": newer,
            "related": related,
            "canonical": request.build_absolute_uri(article.get_absolute_url()),
        },
    )
    if can_view_internal(request.user):
        response.headers["Cache-Control"] = "private, no-store"
    if article.is_internal:
        response.headers["X-Robots-Tag"] = "noindex"
    return response


class Feed(ArticleFeed):
    def title(self):
        return journal()["title"]

    def description(self):
        return journal()["description"]

    def link(self):
        return reverse("django_blog:list")

    @property
    def limit(self):
        return option("FEED_LIMIT", 20)

    def public_articles(self):
        return Article.objects.published()

    def item_description(self, item):
        return escape(item.short_text)

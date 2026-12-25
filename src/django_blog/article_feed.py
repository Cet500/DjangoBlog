"""RSS fields shared by the public blogs."""

from django.contrib.syndication.views import Feed

from .chronology import ordered


class ArticleFeed(Feed):
    def items(self):
        return ordered(self.public_articles().exclude(slug="").defer("rich_content"))[: self.limit]

    def item_title(self, item):
        return item.title

    def item_description(self, item):
        return item.short_text or ""

    def item_pubdate(self, item):
        return item.published_at or item.created_at

    def item_updateddate(self, item):
        return item.updated_at

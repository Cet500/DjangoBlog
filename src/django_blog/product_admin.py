"""Product picker and preview for article editors only."""

import json

from django.core.exceptions import PermissionDenied
from django.db.models import Q
from django.http import JsonResponse
from django.urls import path, reverse_lazy

from .conf import product_registry
from .content.product_markers import parse_key
from .product_embed import card_data, limit, render_cards


class ProductEditorMixin:
    def get_urls(self):
        return [
            path(
                "article-products/",
                self.admin_site.admin_view(self.article_products),
                name="article_products",
            ),
            *super().get_urls(),
        ]

    def formfield_for_dbfield(self, db_field, request, **kwargs):
        field = super().formfield_for_dbfield(db_field, request, **kwargs)
        if field and db_field.name == "rich_content":
            products = product_registry()

            if not products:
                return field
            field.widget.attrs.update(
                {
                    "data-product-url": reverse_lazy(f"{self.admin_site.name}:article_products"),
                    "data-product-types": json.dumps(
                        {key: spec["label"] for key, spec in products.items()}
                    ),
                }
            )
        return field

    def article_products(self, request):
        if not (self.has_change_permission(request) or self.has_add_permission(request)):
            raise PermissionDenied
        products = product_registry()

        if "card" in request.GET:
            keys = [parse_key(key) for key in request.GET.getlist("card")[:25]]
            return JsonResponse({"cards": list(render_cards(keys)), "limit": limit()})

        config = products.get(request.GET.get("model", ""))
        if not config:
            return JsonResponse({"items": []}, status=400)
        query = request.GET.get("q", "").strip()[:100]
        qs = config["queryset"]()
        if query.isascii() and query.isdigit():
            if len(query) > 19 or int(query) > 9223372036854775807:
                return JsonResponse({"items": []})
            qs = qs.filter(pk=int(query))
        elif query:
            if not config.get("search"):
                return JsonResponse({"items": []})
            condition = Q()
            for field in config["search"]:
                condition |= Q(**{field + "__icontains": query})
            qs = qs.filter(condition)
        items = []
        for obj in qs.order_by("pk")[:20]:
            card = card_data(obj, config)
            if card:
                items.append({"id": str(obj.pk), "title": card["title"]})
        return JsonResponse({"items": items})

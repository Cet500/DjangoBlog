"""Opt-in API. Do not mount when the host already supplies its own API."""

from django.urls import path

from . import views

app_name = "django_blog_api"
urlpatterns = [
    path("articles/", views.articles, name="articles"),
    path("articles/<int:pk>/", views.article, name="article"),
    path("categories/", views.categories, name="categories"),
    path("tags/", views.tags, name="tags"),
]

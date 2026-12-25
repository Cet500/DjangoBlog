from django.urls import path

from . import views

app_name = "django_blog"
urlpatterns = [
    path("", views.index, name="list"),
    path("feed/", views.Feed(), name="feed"),
    path("category/<str:slug>/", views.index, {"filter_by": "category"}, name="category"),
    path("tag/<str:slug>/", views.index, {"filter_by": "tag"}, name="tag"),
    path("article/<str:slug>/", views.detail, name="detail"),
]

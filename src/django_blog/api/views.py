from functools import wraps

from django.http import JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_exempt, csrf_protect

from django_blog.conf import configured
from django_blog.contracts import page_items
from django_blog.models import Category, Tag

from . import service
from .inputs import Problem, read_document


def _error(exc):
    return JsonResponse({"error": exc.error}, status=exc.status)


def endpoint(**permissions):
    def decorate(view):
        @csrf_protect
        def session(request, actor, **kwargs):
            return view(request, actor, **kwargs)

        @csrf_exempt
        @never_cache
        @wraps(view)
        def handle(request, **kwargs):
            if request.method not in permissions:
                response = _error(Problem("Method not allowed.", status=405, code="METHOD_NOT_ALLOWED"))
                response["Allow"] = ", ".join(permissions)
                return response
            permission = "django_blog." + permissions[request.method]
            authenticate = configured("API_AUTHENTICATE")
            if authenticate is None:
                # The only cookie-authenticated route is explicitly CSRF-protected.
                actor = request.user
                dispatch = session
            else:
                scheme, _, token = request.headers.get("Authorization", "").partition(" ")
                actor = authenticate(token, permission) if scheme.lower() == "bearer" and token else None
                dispatch = view
            if not actor or not actor.is_authenticated:
                return _error(Problem("Authentication required.", status=401, code="UNAUTHORIZED"))
            if not (actor.is_active and actor.is_staff and actor.has_perm(permission)):
                return _error(Problem("Permission required.", status=403, code="FORBIDDEN"))
            try:
                return dispatch(request, actor, **kwargs)
            except Problem as exc:
                return _error(exc)

        return handle

    return decorate


def _number(request, name, default, minimum, maximum):
    value = request.GET.get(name, str(default))
    if (
        not value.isascii()
        or not value.isdigit()
        or len(value) > 19
        or not minimum <= int(value) <= maximum
    ):
        raise Problem("Out of range.", name)
    return int(value)


def _list(request, queryset, field, describe):
    search = request.GET.get("q", "").strip()
    if len(search) > 255 or "\0" in search:
        raise Problem("Invalid search text.", "q")
    if search:
        queryset = queryset.filter(**{field + "__icontains": search})
    items, after = page_items(
        queryset,
        after_id=_number(request, "after_id", 0, 0, 2**63 - 1),
        limit=_number(request, "limit", 30, 1, 100),
    )
    return JsonResponse({"items": [describe(row) for row in items], "next_after_id": after})


@endpoint(GET="view_article", POST="add_article")
def articles(request, actor):
    if request.method == "GET":
        return _list(
            request, service.directory().defer("rich_content", "toc_json"), "title", service.describe
        )
    document, files = read_document(request)
    body, status = service.create(actor, request.headers.get("Idempotency-Key"), document, files)
    return JsonResponse(body, status=status, headers={"Location": body["url"]})


@endpoint(GET="view_article", PATCH="change_article")
def article(request, actor, pk):
    if request.method == "GET":
        return JsonResponse(service.describe(service.get_article(pk), detail=True))
    document, _ = read_document(request)
    return JsonResponse(service.update(pk, document))


@endpoint(GET="view_category")
def categories(request, actor):
    return _list(
        request,
        Category.visible_to(None),
        "title",
        lambda row: {"id": row.pk, "slug": row.slug, "title": row.title},
    )


@endpoint(GET="view_tag")
def tags(request, actor):
    return _list(
        request, Tag.objects.all(), "name", lambda row: {"id": row.pk, "slug": row.slug, "name": row.name}
    )

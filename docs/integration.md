# Подключение существующего блога

Чтобы сохранить таблицы, историю миграций, имена маршрутов, поля изображений и права сайта, подключите `django_blog.integration`. Этот режим предоставляет общие ресурсы без создания таблиц и регистрации собственных моделей.

```python
INSTALLED_APPS += ["django_blog.integration"]
DJANGO_BLOG = {
    "PRODUCTS": "shop.cards.PRODUCTS",
    "WORDS_PER_MINUTE": 160,
    "IMAGE_SECONDS": 10,
    "PRODUCT_LIMIT": 5,
    "TOPIC_LIMIT": 5,
    "RELATED_LIMIT": 6,
}
```

Все ключи необязательны. Реестр можно передать словарём или указать путь к нему. Регистрируйте только публично доступные объекты и доверенные пути к шаблонам. Закрытые модели, проверку прав, формирование URL, цены и обработку изображений оставьте в проекте.

## Карточки объектов

```python
# shop/cards.py
from .models import Book

PRODUCTS = {
    "shop.book": {
        "label": "Book",
        "queryset": lambda: Book.objects.filter(is_public=True),
        "search": ["title"],
        "template": "shop/book_card.html",
        "fields": {"title": "title", "url": "get_absolute_url", "meta": "author.name"},
    }
}
```

Шаблон получает один словарь `card`. Оставьте стандартное автоэкранирование Django и возвращайте из реестра безопасные URL.

```html
<a href="{{ card.url }}"><strong>{{ card.title }}</strong> {{ card.meta }}</a>
```

Обработчик ищет объекты только среди зарегистрированных типов. Он группирует ключи по типу, выполняет одну выборку на тип и сохраняет порядок маркеров. Отсутствующие и неопубликованные объекты пропускаются. Для полей связанных моделей настройте `select_related` или `prefetch_related` в запросе.

## Обработка текста вне Django

Базовый пакет работает без настройки Django. Те же функции можно использовать в редакторе статей или валидаторе.

```python
from django_blog.content import prepare, render, validate

body = "<h2>Size</h2><p>[stats][stat 12 cm]Length[/stat][/stats]</p>"
validate(body, models={"shop.book"}, positions={1, 2})
stored, toc = prepare(body)
html = render(stored)
```

Функция `validate` отклоняет известные маркеры с ошибками. `prepare` очищает HTML и назначает заголовкам идентификаторы. `render` принимает доверенные функции вывода, в том числе `render_image(position)`, `render_gallery(first, last, index)` и `render_products(keys)`. Последняя должна вернуть по одной HTML-строке на каждый ключ. Для отсутствующего объекта верните пустую строку. Передавайте в `render_prepared` из модуля `pipeline` только очищенный текст.

| Элемент | Пример | Правило по умолчанию |
| --- | --- | --- |
| Изображение | `[image 1]` | Номер позиции в статье |
| Галерея | `[gallery 1 3]` | Обе границы включены. Одинаковые номера выводят одно изображение |
| Статья | `[blog 25]` | До трёх опубликованных статей. Ссылка на саму статью запрещена |
| Объект | `[product shop.book 7]` | До пяти карточек публичных объектов из реестра |
| Вопросы и ответы | `[faq][q]Когда?[/q][a]В пятницу.[/a][/faq]` | Одна или несколько последовательных пар |
| Статистика | `[stats][stat 12 см]Длина[/stat][/stats]` | От одного до четырёх значений в блоке |
| Иконка | `[fa solid check]` | Вставляется в строку. Стили значков подключает сайт |

Помещайте каждый блок в отдельный абзац. Используйте [редактор из пакета](editor.md) либо собственную сборку. После SCEditor загрузите `django_blog/sceditor_init.js` и вызовите `initArticleEditors({selector: "textarea[name=rich_content]"})`. Обычные текстовые поля и элементы `details` работают и без JavaScript. Скрипт `django_blog/article-gallery.js` использует Swiper, если сайт его подключил.

## Модели и шаблоны сайта

Существующая модель может наследовать абстрактный класс `django_blog.lifecycle.ArticleLifecycle` и сохранять собственные поля. Ей нужны `rich_content`, `toc_json`, `reading_time`, `created_at`, `updated_at`, `is_published`, `publish_at`, `published_at` и обратная связь `inline_images`. После локальной подготовки данных вызывайте `super().save()`.

Общие методы выборки доступны в `django_blog.visibility.ArticleQuerySet`. Чтобы применить правила доступа сайта, переопределите статический метод `staff_policy`.

Для собственной разметки изображений настройте единый объект вывода. HTML должны возвращать только доверенные функции, которые экранируют данные. Пакет очищает сохранённый текст, заново строит якоря и раскрывает маркеры в том же порядке, что и самостоятельный блог.

```python
# journal/presentation.py
from django.template.loader import render_to_string
from django.utils.html import format_html
from django_blog.rendering import HostRenderer
from .models import Entry


def picture(image, *, alt, css_class, loading):
    return format_html(
        '<img src="{}" alt="{}" class="{}" loading="{}">',
        image.image.url, alt, css_class, loading,
    )


renderer = HostRenderer(
    public_articles=Entry.objects.published,
    card=lambda post: render_to_string("journal/card.html", {"article": post}),
    picture=picture,
    gallery_template="journal/gallery.html",
)
```

Задайте `DJANGO_BLOG["RENDERER"] = "journal.presentation.renderer"` и выведите `{{ entry.rich_content_html }}`. В каждом слайде есть `picture_html` и `caption`. Шаблон галереи получает `slides` и `gallery_index`. Параметры `prefix` и `slide_key` позволяют сохранить существующие CSS-классы и имена переменных шаблона.

## Публикация и обслуживание

В одном файле настроек используйте один режим. С существующей моделью подключайте `django_blog.integration`. Для встроенных моделей и миграций выбирайте `django_blog`. Модуль `django_blog.editor` работает с обоими режимами.

Если у статьи есть связь с иллюстрациями, подключите сигналы один раз в настройках. Уберите из проекта дублирующие ручные подключения. Если нужны только статика и отдельные функции, пропустите `ARTICLE_MODEL`.

```python
DJANGO_BLOG.update({
    "ARTICLE_MODEL": "journal.Entry",
    "TOPIC_FIELD": "categories",
    "RELATED_FIELD": "related",
    "TIMER": "journal.scheduled.timer",
})

# journal/scheduled.py
from django_blog.publish_timer import PublishTimer
from .models import Entry


def after_publish(pk, deadline, *, request):
    # Invalidate host caches or update a search index here.
    pass


timer = PublishTimer(Entry, after_publish)
```

Чтобы пропустить связь, присвойте `TOPIC_FIELD` или `RELATED_FIELD` значение `None`. Обратная связь `inline_images` должна возвращать объекты с полями `position` и `image`. При их изменении время чтения пересчитывается. Для локализованных сообщений об ошибках используйте `SELF_LINK_ERROR` и `RELATED_LIMIT_ERROR`. В сообщении о лимите можно использовать `%(count)s`.

Запустите `python manage.py blog_recalculate_reading`, чтобы увидеть расхождения. Перед записью сделайте резервную копию базы и проверьте отчёт. Ключ `--apply` обновляет только время чтения порциями по 100 записей.

Для отложенной публикации используйте `python manage.py blog_publish_due` или `django_blog.middleware.ScheduledPublishMiddleware`. Оба способа используют `TIMER`. Если задана прежняя функция `SCHEDULER`, принимающая `request=`, она заменяет обработчик только в middleware.

После фиксации сохранённой статьи процесс сбрасывает локальный таймер. Остальные процессы периодически обновляют своё состояние. Если статьи должны выходить и при отсутствии посетителей, запускайте команду по расписанию.

Перед копированием данных во встроенные таблицы изучите [руководство по переносу](import.md). Режим интеграции сам эти таблицы не создаёт.

# DjangoBlog

**Русский** · [English](docs/en/README.md)

[![Tests](https://github.com/Cet500/DjangoBlog/actions/workflows/tests.yml/badge.svg)](https://github.com/Cet500/DjangoBlog/actions/workflows/tests.yml)

DjangoBlog — приложение для публикации статей на Django. Оно обрабатывает HTML и BB-коды, строит оглавление, считает время чтения и публикует статьи по расписанию. Поддерживает рубрики, свободные теги, галереи, карточки статей и товаров, вопросы и ответы, статистику, навигацию по датам и RSS.

Проект выбирает шаблоны, хранилище файлов, каталог товаров и права доступа для интеграций.

## С чего начать

| Задача | Зависимости | Руководство |
| --- | --- | --- |
| Добавить блог на новый сайт | `[django]` | [Модели, админка и шаблоны](docs/application.md) |
| Подключить существующий блог | `[django]`, при необходимости `[tags]` | [Интеграция с моделями проекта](docs/integration.md) |
| Проверять и обрабатывать статьи вне Django | Базовый пакет | [Обработка текста и справочник BB-кодов](docs/integration.md#обработка-текста-вне-django) |
| Публиковать статьи через API | `[django]` | [Создание, редактирование и отложенная публикация](docs/api.md) |
| Перенести данные из существующей базы | `[django]` | [Пробный перенос и проверка данных](docs/import.md) |

Для установки конкретной версии с GitHub передайте команде `uv add` или `pip install` аргумент `"django-blog[django] @ git+https://github.com/Cet500/DjangoBlog.git@v0.9.3"`.

Выберите один режим подключения. Для нового проекта используйте `django_blog`. Если у сайта уже есть блог, начните с `django_blog.integration`, чтобы сохранить таблицы и историю миграций.

## Локальный запуск

Понадобятся Python 3.12 или новее и uv. Выполните команды из корня репозитория.

```sh
uv venv
uv pip install -e ".[django]"
uv run --no-sync python example/manage.py migrate
uv run --no-sync python example/seed.py
uv run --no-sync python example/manage.py runserver
```

Откройте [демонстрационный блог](http://127.0.0.1:8000/blog/). Чтобы войти в админку, создайте пользователя командой `uv run --no-sync python example/manage.py createsuperuser`.

В примере используется SQLite и подключён [редактор SCEditor](docs/editor.md). Учётная запись автора примеров отключена. Для запуска не нужны внешние сервисы. Настройки примера предназначены только для локальной разработки.

### Что посмотреть в примере

В [описании прогулки](http://127.0.0.1:8000/blog/article/first-light/) показаны статистика и таблица маршрута. В [альбоме](http://127.0.0.1:8000/blog/article/river-sketchbook/) есть галерея, иллюстрация и восемь тегов. В [заметке о птицах](http://127.0.0.1:8000/blog/article/reed-bed/) есть нумерованный список и цитата, а в [заметке о блокноте](http://127.0.0.1:8000/blog/article/pencil-and-paper/) — маркированный список и карточка подборки. В [статье о виадуке](http://127.0.0.1:8000/blog/article/under-the-arches/) можно раскрыть ответы на вопросы и прочитать комментарии.

[Скрипт заполнения](example/seed.py) использует только локальные SVG из репозитория.

Для примера проект [расширяет базовый шаблон](example/templates/django_blog/base.html), подключает [собственную тему](example/static/field_notes/journal.css) и [заменяет шаблон галереи](example/templates/django_blog/gallery.html). Чтобы сравнить галерею со стандартной, временно переименуйте этот файл в проекте и перезапустите сервер. Файлы пакета менять не нужно.

## Проверки

```sh
uv run --no-sync python -m unittest discover -s tests
uv run --no-sync python example/manage.py test example.tests
uv run --no-sync python example/manage.py makemigrations --check --dry-run
```

[История изменений](CHANGELOG.md) · [Лицензия MIT](LICENSE) · [Лицензия SCEditor](src/django_blog/editor/static/assets/sceditor/LICENSE.md)

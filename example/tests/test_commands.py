import subprocess
import sys
from datetime import timedelta
from io import StringIO

from django.contrib.auth import get_user_model
from django.core.management import call_command, get_commands, load_command_class
from django.test import SimpleTestCase, TestCase
from django.utils import timezone

from django_blog.models import Article


class BlogCommands(TestCase):
    def setUp(self):
        self.writer = get_user_model().objects.create_user(username="writer")

    def test_command_imports_work_in_both_discovery_modes(self):
        from pathlib import Path

        from django.core.management import find_commands

        import django_blog

        commands = find_commands(Path(django_blog.__file__).parent / "management")
        for cmd in commands:
            self.assertIn(cmd, get_commands())
            for app in ("django_blog", "django_blog.integration"):
                with self.subTest(app=app, command=cmd):
                    self.assertTrue(load_command_class(app, cmd).help)

    def test_reading_backfill_changes_only_minutes(self):
        article = Article.objects.create(title="River", author=self.writer, rich_content="<p>Words</p>")
        Article.objects.filter(pk=article.pk).update(reading_time=500)
        output = StringIO()
        call_command("blog_recalculate_reading", stdout=output)
        self.assertIn("would update 1", output.getvalue())
        self.assertEqual(Article.objects.get().reading_time, 500)
        call_command("blog_recalculate_reading", "--apply", stdout=output)
        reread = Article.objects.get()
        self.assertEqual(reread.reading_time, article.reading_time)
        self.assertEqual(reread.updated_at, article.updated_at)
        self.assertEqual(reread.rich_content, article.rich_content)
        call_command("blog_recalculate_reading", "--apply", stdout=output)
        self.assertIn("updated 0", output.getvalue())

    def test_due_command_is_idempotent(self):
        deadline = timezone.now() - timedelta(days=1)
        Article.objects.create(title="First", author=self.writer, publish_at=deadline)
        output = StringIO()
        call_command("blog_publish_due", stdout=output)
        call_command("blog_publish_due", stdout=output)
        self.assertEqual(output.getvalue().splitlines(), ["1", "0"])
        self.assertEqual(Article.objects.published().get().published_at, deadline)


class IntegrationDiscovery(SimpleTestCase):
    def test_asset_only_host_does_not_load_native_models_or_tables(self):
        # Exercise Django's real AppConfig and management-command discovery in isolation.
        script = """
import django
from django.conf import settings
settings.configure(
    INSTALLED_APPS=["django.contrib.staticfiles", "django_blog.integration", "django_blog.editor"],
    STATIC_URL="/static/",
)
django.setup()
from django.apps import apps
from django.contrib.staticfiles.finders import find
from django.core.management import get_commands, load_command_class
assert not list(apps.get_models())
assert find("django_blog/sceditor_init.js")
assert find("assets/sceditor/sceditor.min.js")
for name in ("blog_publish_due", "blog_recalculate_reading", "blog_import"):
    owner = get_commands()[name]
    assert owner == "django_blog.integration"
    assert load_command_class(owner, name).help
"""
        result = subprocess.run([sys.executable, "-c", script], capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)

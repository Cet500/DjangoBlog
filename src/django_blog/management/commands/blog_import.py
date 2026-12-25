import json

from django.core.management.base import BaseCommand, CommandError
from django.db import connection
from django.db.migrations.executor import MigrationExecutor

from django_blog.conf import configured
from django_blog.importing import CopyError, copy_blog


class Command(BaseCommand):
    help = "Copy a configured legacy blog into empty native tables. Rehearses and rolls back by default."

    def add_arguments(self, parser):
        mode = parser.add_mutually_exclusive_group()
        mode.add_argument("--apply", action="store_true", help="Commit the verified copy.")
        mode.add_argument(
            "--verify", action="store_true", help="Read and compare both schemas without writing."
        )

    def handle(self, *args, **options):
        executor = MigrationExecutor(connection)
        if executor.migration_plan(executor.loader.graph.leaf_nodes()):
            raise CommandError("Finish pending migrations before importing articles.")
        factory = configured("IMPORT_SOURCE")
        if not factory:
            raise CommandError("Configure DJANGO_BLOG['IMPORT_SOURCE'] with a source factory.")
        try:
            report = copy_blog(factory(), apply=options["apply"], verify_only=options["verify"])
        except CopyError as exc:
            raise CommandError(str(exc)) from exc
        mode = "applied" if options["apply"] else ("verified" if options["verify"] else "rolled back")
        self.stdout.write(json.dumps({"mode": mode, "tables": report}, sort_keys=True))

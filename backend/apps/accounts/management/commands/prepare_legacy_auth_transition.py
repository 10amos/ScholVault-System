from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction


class Command(BaseCommand):
    help = (
        "Prepare an empty Phase 1 database to migrate from auth.User "
        "to ScholVault's custom user model."
    )

    def handle(self, *args, **options):
        with connection.cursor() as cursor:
            tables = set(connection.introspection.table_names(cursor))

        if "accounts_user" in tables:
            self.stdout.write(
                "Custom user table already exists; no preparation needed."
            )
            return
        if "auth_user" not in tables or "django_admin_log" not in tables:
            self.stdout.write("No legacy Phase 1 authentication schema detected.")
            return

        with transaction.atomic(), connection.cursor() as cursor:
            cursor.execute("SELECT COUNT(*) FROM auth_user")
            user_count = cursor.fetchone()[0]
            cursor.execute("SELECT COUNT(*) FROM django_admin_log")
            log_count = cursor.fetchone()[0]
            if user_count or log_count:
                raise CommandError(
                    "The legacy auth_user or django_admin_log table contains data. "
                    "No changes were made; migrate existing users and admin history "
                    "with a reviewed data migration before switching AUTH_USER_MODEL."
                )

            cursor.execute(
                "SELECT name FROM django_migrations WHERE app = %s",
                ["admin"],
            )
            applied_admin_migrations = {row[0] for row in cursor.fetchall()}
            if not applied_admin_migrations:
                raise CommandError(
                    "The admin log table exists without recorded admin migrations; "
                    "inspect this database before preparing it."
                )

            cursor.execute("DROP TABLE django_admin_log")
            cursor.execute("DELETE FROM django_migrations WHERE app = %s", ["admin"])

        self.stdout.write(
            self.style.SUCCESS(
                "Removed the empty legacy admin log and its migration records. "
                "The next migrate command will recreate it with the custom user FK."
            )
        )

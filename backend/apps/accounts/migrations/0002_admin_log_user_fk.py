from django.db import migrations

FORWARD_SQL = """
DO $$
DECLARE
    column_type text;
    old_constraint text;
BEGIN
    SELECT data_type INTO column_type
      FROM information_schema.columns
     WHERE table_name = 'django_admin_log' AND column_name = 'user_id';
    IF column_type = 'bigint' THEN
        SELECT conname INTO old_constraint
          FROM pg_constraint
         WHERE conrelid = 'django_admin_log'::regclass
           AND confrelid = 'auth_user'::regclass
           AND contype = 'f';
        IF old_constraint IS NOT NULL THEN
            EXECUTE format(
                'ALTER TABLE django_admin_log DROP CONSTRAINT %I',
                old_constraint
            );
        END IF;
        ALTER TABLE django_admin_log
            ALTER COLUMN user_id TYPE uuid USING NULL::uuid;
        ALTER TABLE django_admin_log
            ADD CONSTRAINT django_admin_log_user_id_accounts_user_fk
            FOREIGN KEY (user_id) REFERENCES accounts_user(id)
            DEFERRABLE INITIALLY DEFERRED;
    END IF;
END;
$$;
"""

REVERSE_SQL = """
DO $$
DECLARE
    column_type text;
    new_constraint text;
BEGIN
    SELECT data_type INTO column_type
      FROM information_schema.columns
     WHERE table_name = 'django_admin_log' AND column_name = 'user_id';
    IF column_type = 'uuid' THEN
        SELECT conname INTO new_constraint
          FROM pg_constraint
         WHERE conrelid = 'django_admin_log'::regclass
           AND confrelid = 'accounts_user'::regclass
           AND contype = 'f';
        IF new_constraint IS NOT NULL THEN
            EXECUTE format(
                'ALTER TABLE django_admin_log DROP CONSTRAINT %I',
                new_constraint
            );
        END IF;
        ALTER TABLE django_admin_log
            ALTER COLUMN user_id TYPE bigint USING NULL::bigint;
        ALTER TABLE django_admin_log
            ADD CONSTRAINT django_admin_log_user_id_c564eba6_fk_auth_user_id
            FOREIGN KEY (user_id) REFERENCES auth_user(id)
            DEFERRABLE INITIALLY DEFERRED;
    END IF;
END;
$$;
"""


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0001_initial"),
        ("admin", "0003_logentry_add_action_flag_choices"),
    ]

    operations = [migrations.RunSQL(FORWARD_SQL, REVERSE_SQL)]

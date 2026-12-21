from django.db import migrations

FORWARD_SQL = """
CREATE FUNCTION scholvault_guard_class_teacher_assignment()
RETURNS trigger AS $$
BEGIN
    IF NOT EXISTS (
        SELECT 1
          FROM academics_class
         WHERE id = NEW.class_level_id
           AND school_id = NEW.school_id
    ) THEN
        RAISE EXCEPTION 'teacher assignment class must belong to its school';
    END IF;
    IF NOT EXISTS (
        SELECT 1
          FROM accounts_schoolmembership
         WHERE user_id = NEW.teacher_id
           AND school_id = NEW.school_id
           AND role = 'TEACHER'
           AND is_active
    ) THEN
        RAISE EXCEPTION 'teacher assignment requires an active teacher membership';
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;
CREATE TRIGGER academics_teacher_assignment_guard
    BEFORE INSERT OR UPDATE OF school_id, class_level_id, teacher_id
    ON academics_classteacherassignment
    FOR EACH ROW EXECUTE FUNCTION scholvault_guard_class_teacher_assignment();
"""

REVERSE_SQL = """
DROP TRIGGER IF EXISTS academics_teacher_assignment_guard
    ON academics_classteacherassignment;
DROP FUNCTION IF EXISTS scholvault_guard_class_teacher_assignment();
"""


class Migration(migrations.Migration):
    dependencies = [
        ("academics", "0002_classteacherassignment"),
        ("accounts", "0003_schoolmembership_accounts_school_role_valid"),
    ]

    operations = [migrations.RunSQL(FORWARD_SQL, REVERSE_SQL)]

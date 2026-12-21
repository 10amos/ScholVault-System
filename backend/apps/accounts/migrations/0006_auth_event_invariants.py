from django.db import migrations

FORWARD_SQL = """
CREATE FUNCTION scholvault_guard_parent_registration_invitation()
RETURNS trigger AS $$
DECLARE
    student_school uuid;
BEGIN
    SELECT school_id INTO student_school
      FROM students_student
     WHERE id = NEW.student_id;
    IF student_school IS NULL OR student_school IS DISTINCT FROM NEW.school_id THEN
        RAISE EXCEPTION 'parent registration invitation student must belong to its school';
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;
CREATE TRIGGER accounts_parent_invitation_tenant_guard
    BEFORE INSERT OR UPDATE OF school_id, student_id
    ON accounts_parentregistrationinvitation
    FOR EACH ROW EXECUTE FUNCTION scholvault_guard_parent_registration_invitation();

CREATE FUNCTION scholvault_prevent_auth_event_mutation()
RETURNS trigger AS $$
BEGIN
    RAISE EXCEPTION 'authentication events are append-only';
END;
$$ LANGUAGE plpgsql;
CREATE TRIGGER accounts_auth_event_append_only
    BEFORE UPDATE OR DELETE ON accounts_authevent
    FOR EACH ROW EXECUTE FUNCTION scholvault_prevent_auth_event_mutation();
"""

REVERSE_SQL = """
DROP TRIGGER IF EXISTS accounts_auth_event_append_only ON accounts_authevent;
DROP FUNCTION IF EXISTS scholvault_prevent_auth_event_mutation();
DROP TRIGGER IF EXISTS accounts_parent_invitation_tenant_guard
    ON accounts_parentregistrationinvitation;
DROP FUNCTION IF EXISTS scholvault_guard_parent_registration_invitation();
"""


class Migration(migrations.Migration):
    dependencies = [
        (
            "accounts",
            "0005_parentregistrationinvitation_acc_parent_inv_values_valid_and_more",
        ),
        ("students", "0001_initial"),
    ]

    operations = [migrations.RunSQL(FORWARD_SQL, REVERSE_SQL)]

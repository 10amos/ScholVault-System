import json

from django.core.serializers.json import DjangoJSONEncoder

from apps.audit.models import AuditLog


def _json_safe(value):
    return json.loads(json.dumps(value, cls=DjangoJSONEncoder, default=str))


def record_audit_log(
    *,
    school,
    user,
    action,
    instance,
    previous_values=None,
    new_values=None,
    request=None,
):
    ip_address = None
    user_agent = ""
    if request is not None:
        ip_address = request.META.get("REMOTE_ADDR")
        user_agent = request.META.get("HTTP_USER_AGENT", "")[:1000]

    return AuditLog.objects.create(
        school=school,
        user=user,
        action=action,
        entity_type=f"{instance._meta.app_label}.{instance._meta.model_name}",
        entity_id=instance.pk,
        previous_values=_json_safe(previous_values or {}),
        new_values=_json_safe(new_values or {}),
        ip_address=ip_address,
        user_agent=user_agent,
    )


def snapshot(instance, field_names):
    values = {}
    for field_name in field_names:
        field = instance._meta.get_field(field_name)
        if field.is_relation:
            values[field_name] = str(getattr(instance, f"{field_name}_id"))
        else:
            values[field_name] = getattr(instance, field_name)
    return _json_safe(values)

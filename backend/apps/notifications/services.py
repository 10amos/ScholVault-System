from django.conf import settings
from django.core.exceptions import ImproperlyConfigured, ValidationError
from django.core.mail import EmailMessage
from django.core.validators import validate_email


def send_contact_inquiry(*, name, email, organisation, role, enquiry_type, message):
    recipient = settings.CONTACT_INQUIRY_RECIPIENT
    if not recipient:
        raise ImproperlyConfigured("The contact enquiry recipient is not configured.")
    try:
        validate_email(recipient)
    except ValidationError as exc:
        raise ImproperlyConfigured(
            "The contact enquiry recipient must be a valid email address."
        ) from exc

    body = "\n".join(
        (
            f"Name: {name}",
            f"Email: {email}",
            f"School or organisation: {organisation}",
            f"Role: {role}",
            f"Enquiry type: {enquiry_type}",
            "",
            message,
        )
    )
    return EmailMessage(
        subject=f"ScholVault website enquiry: {enquiry_type}",
        body=body,
        from_email=settings.DEFAULT_FROM_EMAIL,
        to=[recipient],
        reply_to=[email],
    ).send(fail_silently=False)

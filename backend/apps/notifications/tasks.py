from celery import shared_task
from django.conf import settings
from django.core.mail import send_mail


@shared_task
def send_financial_notification(subject, message, recipients):
    return send_mail(
        subject,
        message,
        settings.DEFAULT_FROM_EMAIL,
        recipients,
        fail_silently=False,
    )

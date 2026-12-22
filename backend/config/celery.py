"""Celery application configuration."""

import os

from celery import Celery
from celery.schedules import crontab
from django.conf import settings

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

app = Celery("scholvault")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()

app.conf.update(
    broker_url=os.environ.get("CELERY_BROKER_URL", "redis://localhost:6379/0"),
    result_backend=os.environ.get("CELERY_RESULT_BACKEND", "redis://localhost:6379/1"),
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="Africa/Lagos",
    enable_utc=True,
    beat_schedule={
        "verify-pending-wallet-deposits": {
            "task": "apps.payments.tasks.verify_pending_deposits",
            "schedule": 15 * 60,
        },
        "detect-uncredited-wallet-deposits": {
            "task": "apps.payments.tasks.detect_uncredited_deposits",
            "schedule": crontab(hour=2, minute=0),
        },
        "review-failed-payment-intents": {
            "task": "apps.payments.tasks.review_failed_payment_intents",
            "schedule": crontab(hour=2, minute=30),
        },
        "identify-due-collection-plans": {
            "task": "apps.collections.tasks.identify_due_payment_plans",
            "schedule": settings.COLLECTION_SCHEDULER_INTERVAL_SECONDS,
        },
        "retry-failed-collections": {
            "task": "apps.collections.tasks.retry_failed_collections",
            "schedule": crontab(minute="*/5"),
        },
        "mark-overdue-collection-invoices": {
            "task": "apps.collections.tasks.mark_overdue_invoices",
            "schedule": crontab(hour=1, minute=10),
        },
        "update-collection-plan-status": {
            "task": "apps.collections.tasks.update_payment_plan_status",
            "schedule": crontab(minute="*/10"),
        },
        "notify-upcoming-collections": {
            "task": "apps.collections.tasks.notify_upcoming_collections",
            "schedule": crontab(minute=0),
        },
        "detect-stale-collection-attempts": {
            "task": "apps.collections.tasks.detect_stale_collection_attempts",
            "schedule": crontab(minute="*/5"),
        },
        "generate-daily-collection-summary": {
            "task": "apps.collections.tasks.generate_collection_summary",
            "schedule": crontab(hour=23, minute=55),
        },
    },
)

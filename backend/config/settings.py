"""Django settings for the ScholVault API."""

from datetime import timedelta
from pathlib import Path

import environ
from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent
env = environ.Env(
    DJANGO_DEBUG=(bool, False),
    EMAIL_PORT=(int, 587),
    EMAIL_USE_TLS=(bool, True),
)
environ.Env.read_env(BASE_DIR / ".env")

SECRET_KEY = env("DJANGO_SECRET_KEY")
DEBUG = env.bool("DJANGO_DEBUG", default=False)
ALLOWED_HOSTS = env.list("DJANGO_ALLOWED_HOSTS", default=["localhost", "127.0.0.1"])

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.postgres",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "rest_framework_simplejwt.token_blacklist",
    "corsheaders",
    "apps.core",
    "apps.accounts",
    "apps.schools",
    "apps.academics",
    "apps.students",
    "apps.parents",
    "apps.fees",
    "apps.wallets",
    "apps.ledger",
    "apps.payments",
    "apps.collections",
    "apps.invoices",
    "apps.notifications",
    "apps.audit",
]

AUTH_USER_MODEL = "accounts.User"

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"
TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]
WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

DATABASE_URL = env("DATABASE_URL", default="")
if DATABASE_URL:
    DATABASES = {"default": env.db("DATABASE_URL")}
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": env("POSTGRES_DB"),
            "USER": env("POSTGRES_USER"),
            "PASSWORD": env("POSTGRES_PASSWORD"),
            "HOST": env("POSTGRES_HOST"),
            "PORT": env("POSTGRES_PORT"),
            "CONN_MAX_AGE": 60,
        }
    }

LANGUAGE_CODE = "en-us"
TIME_ZONE = "Africa/Lagos"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
MEDIA_URL = "media/"
MEDIA_ROOT = BASE_DIR / "media"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

CORS_ALLOWED_ORIGINS = env.list(
    "CORS_ALLOWED_ORIGINS",
    default=env.list(
        "ALLOWED_FRONTEND_ORIGINS",
        default=["http://localhost:3000"],
    ),
)
CORS_ALLOW_CREDENTIALS = True
CSRF_TRUSTED_ORIGINS = env.list(
    "CSRF_TRUSTED_ORIGINS",
    default=["http://localhost:3000"],
)
CSRF_COOKIE_HTTPONLY = True
CSRF_COOKIE_SECURE = env.bool("JWT_COOKIE_SECURE", default=not DEBUG)
CSRF_COOKIE_SAMESITE = env("JWT_COOKIE_SAMESITE", default="Lax")
CSRF_COOKIE_DOMAIN = env("JWT_COOKIE_DOMAIN", default=None) or None

REST_FRAMEWORK = {
    "DEFAULT_VERSIONING_CLASS": "rest_framework.versioning.NamespaceVersioning",
    "DEFAULT_VERSION": "v1",
    "ALLOWED_VERSIONS": ["v1"],
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_PARSER_CLASSES": ["rest_framework.parsers.JSONParser"],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "apps.accounts.authentication.CookieJWTAuthentication",
    ],
    "DEFAULT_THROTTLE_RATES": {
        "auth_login": "5/min",
        "auth_register": "5/hour",
        "auth_password_reset": "3/hour",
        "auth_email": "3/hour",
        "auth_invitation": "20/hour",
        "payment_initialize": "10/minute",
        "payment_status": "30/minute",
        "wallet_invoice_payment": "10/minute",
        "refund_request": "5/hour",
        "contact": env("CONTACT_EMAIL_THROTTLE_RATE", default="5/hour"),
    },
}
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.redis.RedisCache",
        "LOCATION": env("AUTH_CACHE_URL", default="redis://localhost:6379/2"),
        "KEY_PREFIX": "scholvault",
    }
}

AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": (
            "django.contrib.auth.password_validation."
            "UserAttributeSimilarityValidator"
        ),
    },
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
        "OPTIONS": {"min_length": 12},
    },
    {
        "NAME": "django.contrib.auth.password_validation.CommonPasswordValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.NumericPasswordValidator",
    },
]
PASSWORD_RESET_TIMEOUT = env.int("PASSWORD_RESET_TIMEOUT", default=3600)

JWT_ACCESS_TOKEN_LIFETIME = env.int("JWT_ACCESS_TOKEN_LIFETIME", default=300)
JWT_REFRESH_TOKEN_LIFETIME = env.int("JWT_REFRESH_TOKEN_LIFETIME", default=604800)
JWT_COOKIE_SECURE = env.bool("JWT_COOKIE_SECURE", default=not DEBUG)
JWT_COOKIE_SAMESITE = env("JWT_COOKIE_SAMESITE", default="Lax")
JWT_COOKIE_DOMAIN = env("JWT_COOKIE_DOMAIN", default=None) or None
JWT_ACCESS_COOKIE_NAME = env("JWT_ACCESS_COOKIE_NAME", default="scholvault_access")
JWT_REFRESH_COOKIE_NAME = env("JWT_REFRESH_COOKIE_NAME", default="scholvault_refresh")
JWT_ACTIVE_SCHOOL_COOKIE_NAME = env(
    "JWT_ACTIVE_SCHOOL_COOKIE_NAME",
    default="scholvault_active_school",
)

SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(seconds=JWT_ACCESS_TOKEN_LIFETIME),
    "REFRESH_TOKEN_LIFETIME": timedelta(seconds=JWT_REFRESH_TOKEN_LIFETIME),
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
    "AUTH_HEADER_TYPES": ("Bearer",),
    "USER_ID_FIELD": "id",
    "USER_ID_CLAIM": "user_id",
    "UPDATE_LAST_LOGIN": True,
}

EMAIL_PROVIDER = (
    env(
        "EMAIL_PROVIDER",
        default="FILE" if DEBUG else "RESEND",
    )
    .strip()
    .upper()
)
EMAIL_FILE_PATH = env("EMAIL_FILE_PATH", default=str(BASE_DIR / "dev-emails"))
RESEND_API_KEY = env("RESEND_API_KEY", default="")
CONTACT_INQUIRY_RECIPIENT = env("CONTACT_INQUIRY_RECIPIENT", default="").strip()
if EMAIL_PROVIDER == "RESEND":
    if not RESEND_API_KEY:
        raise ImproperlyConfigured(
            "RESEND_API_KEY is required when EMAIL_PROVIDER is RESEND."
        )
    EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
    EMAIL_HOST = "smtp.resend.com"
    EMAIL_PORT = env.int("RESEND_SMTP_PORT", default=587)
    EMAIL_HOST_USER = "resend"
    EMAIL_HOST_PASSWORD = RESEND_API_KEY
    EMAIL_USE_TLS = True
    EMAIL_USE_SSL = False
elif EMAIL_PROVIDER in {"FILE", "SMTP"}:
    EMAIL_BACKEND = env(
        "EMAIL_BACKEND",
        default=(
            "django.core.mail.backends.filebased.EmailBackend"
            if EMAIL_PROVIDER == "FILE"
            else "django.core.mail.backends.smtp.EmailBackend"
        ),
    )
    EMAIL_HOST = env("EMAIL_HOST", default="")
    EMAIL_PORT = env.int("EMAIL_PORT", default=587)
    EMAIL_HOST_USER = env("EMAIL_HOST_USER", default="")
    EMAIL_HOST_PASSWORD = env("EMAIL_HOST_PASSWORD", default="")
    EMAIL_USE_TLS = env.bool("EMAIL_USE_TLS", default=True)
else:
    raise ImproperlyConfigured("EMAIL_PROVIDER must be FILE, SMTP, or RESEND.")
DEFAULT_FROM_EMAIL = env(
    "DEFAULT_FROM_EMAIL", default="ScholVault <no-reply@localhost>"
)
FRONTEND_URL = env("FRONTEND_URL", default="http://localhost:3000").rstrip("/")
COLLECTION_SCHEDULER_INTERVAL_SECONDS = env.int(
    "COLLECTION_SCHEDULER_INTERVAL_SECONDS",
    default=60,
)
COLLECTION_REMINDER_DAYS = env.int("COLLECTION_REMINDER_DAYS", default=3)
COLLECTION_STALE_ATTEMPT_MINUTES = env.int(
    "COLLECTION_STALE_ATTEMPT_MINUTES",
    default=15,
)
if (
    COLLECTION_SCHEDULER_INTERVAL_SECONDS < 10
    or COLLECTION_SCHEDULER_INTERVAL_SECONDS > 86_400
    or COLLECTION_REMINDER_DAYS < 1
    or COLLECTION_REMINDER_DAYS > 90
    or COLLECTION_STALE_ATTEMPT_MINUTES < 1
    or COLLECTION_STALE_ATTEMPT_MINUTES > 1_440
):
    raise ValueError("Collection scheduler settings must be positive and bounded.")
PAYMENT_PROVIDER = env(
    "PAYMENT_PROVIDER",
    default="PAYSTACK",
).upper()
PAYSTACK_SECRET_KEY = env("PAYSTACK_SECRET_KEY", default="")
FLUTTERWAVE_SECRET_KEY = env("FLUTTERWAVE_SECRET_KEY", default="")
FLUTTERWAVE_SECRET_HASH = env("FLUTTERWAVE_SECRET_HASH", default="")
PAYMENT_LIVE_PROCESSING_ENABLED = False
PAYSTACK_API_BASE_URL = env(
    "PAYSTACK_API_BASE_URL",
    default="https://api.paystack.co",
)
SECURE_SSL_REDIRECT = env.bool("DJANGO_SECURE_SSL_REDIRECT", default=not DEBUG)
SECURE_HSTS_SECONDS = env.int(
    "DJANGO_SECURE_HSTS_SECONDS",
    default=0 if DEBUG else 31_536_000,
)
SECURE_HSTS_INCLUDE_SUBDOMAINS = env.bool(
    "DJANGO_SECURE_HSTS_INCLUDE_SUBDOMAINS",
    default=not DEBUG,
)
SECURE_HSTS_PRELOAD = env.bool("DJANGO_SECURE_HSTS_PRELOAD", default=not DEBUG)
SESSION_COOKIE_SECURE = not DEBUG

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "standard": {
            "format": "{levelname} {asctime} {name}: {message}",
            "style": "{",
        },
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "standard",
        },
    },
    "root": {"handlers": ["console"], "level": "INFO"},
    "loggers": {
        "django": {"handlers": ["console"], "level": "INFO", "propagate": False},
    },
}

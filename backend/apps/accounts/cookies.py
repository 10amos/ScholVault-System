from django.conf import settings


def _cookie_options(path, *, http_only=True):
    options = {
        "path": path,
        "secure": settings.JWT_COOKIE_SECURE,
        "httponly": http_only,
        "samesite": settings.JWT_COOKIE_SAMESITE,
    }
    if settings.JWT_COOKIE_DOMAIN:
        options["domain"] = settings.JWT_COOKIE_DOMAIN
    return options


def set_auth_cookies(response, *, access_token, refresh_token):
    access_lifetime = settings.SIMPLE_JWT["ACCESS_TOKEN_LIFETIME"]
    refresh_lifetime = settings.SIMPLE_JWT["REFRESH_TOKEN_LIFETIME"]
    response.set_cookie(
        settings.JWT_ACCESS_COOKIE_NAME,
        str(access_token),
        max_age=int(access_lifetime.total_seconds()),
        **_cookie_options("/"),
    )
    response.set_cookie(
        settings.JWT_REFRESH_COOKIE_NAME,
        str(refresh_token),
        max_age=int(refresh_lifetime.total_seconds()),
        **_cookie_options("/api/v1/auth/"),
    )
    return response


def set_active_school_cookie(response, school_id):
    response.set_cookie(
        settings.JWT_ACTIVE_SCHOOL_COOKIE_NAME,
        str(school_id),
        max_age=30 * 24 * 60 * 60,
        **_cookie_options("/api/v1/"),
    )
    return response


def clear_auth_cookies(response):
    for name, path in (
        (settings.JWT_ACCESS_COOKIE_NAME, "/"),
        (settings.JWT_REFRESH_COOKIE_NAME, "/api/v1/auth/"),
        (settings.JWT_ACTIVE_SCHOOL_COOKIE_NAME, "/api/v1/"),
    ):
        response.set_cookie(
            name,
            "",
            max_age=0,
            **_cookie_options(path),
        )
    return response

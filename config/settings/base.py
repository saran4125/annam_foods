"""Settings shared by every environment."""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent.parent

INSTALLED_APPS = [
    "huey.contrib.djhuey",
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "apps.tenancy",
    "apps.catalog",
    "apps.delivery",
    "apps.content",
    "apps.storefront",
    "apps.messaging",
    "apps.orders",
    "apps.payments",
    "apps.billing",
    "apps.jobs",
    "apps.owner",
    "apps.operations",
]

MIDDLEWARE = [
    "apps.tenancy.middleware.ManagedDomainHostMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    # Resolves Host -> Tenant. Must sit after auth so admin/staff views
    # can still resolve a tenant from the session when on the admin host.
    "apps.tenancy.middleware.TenantMiddleware",
    "apps.operations.middleware.StaffProtectionMiddleware",
    "apps.storefront.middleware.GuestOrderCookieMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "apps.tenancy.context.tenant",
                "apps.storefront.context.storefront",
            ],
        },
    },
]

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "en-in"
TIME_ZONE = "Asia/Kolkata"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"

MEDIA_URL = "media/"
MEDIA_ROOT = BASE_DIR / "media"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# A stale form (token renewed by a login elsewhere, or a page left open) gets a
# friendly reload instead of a raw 403, and the reason is logged.
CSRF_FAILURE_VIEW = "apps.storefront.views.csrf_failure"

# Django 6 will default URLField to https; opt in now so the behaviour
# doesn't change under us at upgrade time.
FORMS_URLFIELD_ASSUME_HTTPS = True

# Historical provider-callback host; no platform or Django admin UI is exposed.
PLATFORM_HOST = os.environ.get("PLATFORM_HOST", "admin.localhost").strip().lower()

HUEY = {
    "name": "seerkitchen",
    "huey_class": "huey.RedisHuey",
    "connection": {"url": os.environ.get("REDIS_URL", "redis://127.0.0.1:6389/0")},
    "consumer": {"workers": 2, "worker_type": "thread", "periodic": True},
    "immediate": False,
}

# Public subdomain base; DNS/hosting/TLS must also be configured externally.
TENANT_BASE_DOMAIN = os.environ.get("TENANT_BASE_DOMAIN", "").strip().lower()

# Preparing a domain never changes live routing. Enable connection only at cutover.
DOMAIN_CONNECTIONS_ENABLED = os.environ.get("DOMAIN_CONNECTIONS_ENABLED", "0") == "1"
DOMAIN_CNAME_TARGET = os.environ.get("DOMAIN_CNAME_TARGET", os.environ.get("RENDER_EXTERNAL_HOSTNAME", "")).strip().lower()
DOMAIN_APEX_IPV4 = os.environ.get("DOMAIN_APEX_IPV4", "").strip()
DOMAIN_HOSTING_PROVIDER = os.environ.get("DOMAIN_HOSTING_PROVIDER", "render").strip().lower()
RENDER_API_KEY = os.environ.get("RENDER_API_KEY", "")
RENDER_SERVICE_ID = os.environ.get("RENDER_SERVICE_ID", "")

# Production is dedicated to Annam; development can exercise scoped model isolation.
STORE_SLUG = os.environ.get("STORE_SLUG", "").strip().lower()

STORAGES = {"default": {"BACKEND": "apps.content.storage.RecoverableImageStorage"}, "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"}}

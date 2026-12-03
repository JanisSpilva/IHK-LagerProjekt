
import os

from django.core.exceptions import ImproperlyConfigured

from .settings import *


# Production configuration
DEBUG = False

SECRET_KEY = os.environ.get(
    'DJANGO_PRODUCTION_SECRET_KEY', ''
)

if (
    len(SECRET_KEY) < 50
    or len(set(SECRET_KEY)) < 5
    or SECRET_KEY.startswith('django-insecure-')
):
    raise ImproperlyConfigured(
        'Production requires a strong secret key.'
    )

ALLOWED_HOSTS = [
    host.strip()
    for host in os.environ.get(
        'DJANGO_ALLOWED_HOSTS', ''
    ).split(',')
    if host.strip()
]

if not ALLOWED_HOSTS or '*' in ALLOWED_HOSTS:
    raise ImproperlyConfigured(
        'Production requires explicit allowed hosts.'
    )


# HTTPS security
SECURE_SSL_REDIRECT = True

SESSION_COOKIE_SECURE = True
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = 'Lax'

CSRF_COOKIE_SECURE = True
CSRF_COOKIE_SAMESITE = 'Lax'


# Browser security
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = 'same-origin'

X_FRAME_OPTIONS = 'DENY'


# Enable HSTS after HTTPS deployment is verified
SECURE_HSTS_SECONDS = 0
SECURE_HSTS_INCLUDE_SUBDOMAINS = False
SECURE_HSTS_PRELOAD = False


# Production static files
STATIC_ROOT = BASE_DIR / 'staticfiles'

"""Schema/seed commands for a dedicated PHP testing PostgreSQL database only."""
import os
import re
from django.core.exceptions import ImproperlyConfigured

name = os.environ.get('POSTGRES_DB', '')
if (os.environ.get('PHP_PREVIEW_DATABASE') != 'postgres'
        or not re.fullmatch(r'annam_php_test(?:_[a-z0-9]+)*', name)
        or os.environ.get('APP_ENV') != 'preview'
        or os.environ.get('PAYMENTS_ENABLED') != '0'
        or os.environ.get('MESSAGING_ENABLED') != '0'):
    raise ImproperlyConfigured('Use a dedicated annam_php_test database with preview providers disabled.')

if os.environ.get('DATABASE_SSLMODE','require') not in ('require','verify-ca','verify-full') and os.environ.get('POSTGRES_HOST') not in ('127.0.0.1','localhost','::1'):
    raise ImproperlyConfigured('Remote PostgreSQL preview connections require TLS.')

from .prod import *  # noqa: E402,F401,F403

DATABASES['default']['OPTIONS'] = {'sslmode': os.environ.get('DATABASE_SSLMODE', 'require')}
DATABASES['default']['CONN_MAX_AGE'] = 0
MEDIA_ROOT = os.environ.get('MEDIA_ROOT', '/tmp/annam-php-preview/media')

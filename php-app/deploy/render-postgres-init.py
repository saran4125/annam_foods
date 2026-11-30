"""Initialize only an empty, explicitly named PHP test database; preserve redeploys."""
import os
from pathlib import Path
import runpy
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
os.environ['DJANGO_SETTINGS_MODULE'] = 'config.settings.render_postgres_preview'

import django
django.setup()
from django.core.management import call_command
from django.db import connection

# A database-held marker survives container replacement. The advisory lock also
# prevents two startup attempts from initializing/seeding the same store at once.
with connection.cursor() as cursor:
    cursor.execute("SELECT pg_advisory_lock(hashtext('annam-php-test-bootstrap'))")
    try:
        cursor.execute("SELECT tablename FROM pg_tables WHERE schemaname='public'")
        tables = {row[0] for row in cursor.fetchall()}
        if tables and 'php_preview_storage' not in tables:
            raise RuntimeError('Existing unmarked database refused. Restore/import it through a reviewed migration, not startup seeding.')
        cursor.execute("CREATE TABLE IF NOT EXISTS php_preview_storage (id integer PRIMARY KEY CHECK (id=1), ready boolean NOT NULL DEFAULT FALSE, catalog_prepared boolean NOT NULL DEFAULT FALSE)")
        cursor.execute('INSERT INTO php_preview_storage(id) VALUES(1) ON CONFLICT(id) DO NOTHING')
        cursor.execute('SELECT ready,catalog_prepared FROM php_preview_storage WHERE id=1')
        ready, catalog_prepared = cursor.fetchone()
        call_command('migrate', interactive=False, verbosity=0)
        if not ready:
            os.environ.update(SEED_ONLY_IF_EMPTY='1', SEED_SYNC_OWNER='0', SEED_DOWNLOAD_ASSETS='0', SEED_RESTORE_MEDIA='0')
            try:
                runpy.run_path(str(ROOT / 'scripts/seed_local.py'), run_name='__main__')
            except SystemExit as exc:
                if exc.code not in (None, 0):
                    raise
            cursor.execute('UPDATE php_preview_storage SET ready=TRUE WHERE id=1')
        if not catalog_prepared:
            directory = Path(os.environ.get('PREVIEW_DATA_ROOT', '/tmp/annam-php-preview'))
            directory.mkdir(parents=True, exist_ok=True)
            (directory / 'new-catalog').touch()
        print('Dedicated PHP test PostgreSQL ready; existing orders, accounts and invoice sequences preserved.')
    finally:
        cursor.execute("SELECT pg_advisory_unlock(hashtext('annam-php-test-bootstrap'))")

# Separate PostgreSQL storage for the PHP test site

Prepared on `php-test-postgres-storage`. This configuration has been rehearsed
locally; it has not been applied to the existing Render service.

The current default preview uses SQLite in `/tmp`. Render replaces that directory
when it replaces the app container. Use a separately provisioned PostgreSQL
database for PHP testing, keeping the Python database independent.

## Before switching Render

1. Back up the current PHP SQLite database and uploaded media before any redeploy.
   Keep the existing app secrets and owner credentials. Protect the backup because
   it contains customer information. A fresh PostgreSQL database does not import
   those orders automatically; review and perform that migration before cutover
   if the existing test records must be retained.
2. Connect Render and inspect existing database resources. Use a database named
   `annam_php_test` (or `annam_php_test_<suffix>`) and its own credentials. Do not
   connect the Python database. Confirm the selected plan's price and retention
   limits before creating it; this manifest does not purchase a database.
3. Preserve `APP_SECRET`, `SECRET_KEY`, `SECRETS_KEY`, `SEED_OWNER_USERNAME` and
   `SEED_OWNER_PASSWORD`. Set the connection values shown in
   `render.php-postgres-test.yaml`: `PHP_PREVIEW_DATABASE=postgres`, `POSTGRES_HOST`,
   `POSTGRES_PORT`, `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, and
   `DATABASE_SSLMODE=require`. Store secrets in Render, never source control.
4. Merge the reviewed branch and apply the environment changes together. The
   ordinary `render.yaml` is deliberately unchanged to avoid an accidental
   storage switch. Keep `PAYMENTS_ENABLED=0` and `MESSAGING_ENABLED=0`.
5. Verify health, admin login, order/invoice generation and image uploads. Restart
   the service and verify the same records, invoice numbers and photo bytes remain.

Startup migrates the dedicated PostgreSQL schema and seeds only its initial
catalog. A database marker prevents reseeding when the container is replaced.
Existing unmarked databases are refused so startup cannot seed an unknown store.
Missing PostgreSQL configuration or an unavailable database stops startup; it
does not silently create temporary SQLite storage. Public uploaded image backups
are stored in the database and restored to the new container. Invoice files can
be regenerated from stored bill records. App sessions remain temporary, so users
may need to sign in again after a deploy.

## Local verification

A disposable `annam_php_test_storage` PostgreSQL database was initialized, then a
test order and COD invoice were created and a product image uploaded. A fresh
container with an empty local media directory retained the exact order total,
invoice number, unpaid state, stock remainder, admin password hash and uploaded
image hash. Native tests also cover rejection of a Python database name and an
attempt to use SQLite while PostgreSQL mode is selected.

This proves the startup path locally. It does not prove Render has been switched,
that current SQLite records have been imported, or that a particular Render plan
provides indefinite retention. Backups remain necessary for the selected database.

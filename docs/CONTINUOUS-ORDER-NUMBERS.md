# Continuous order numbers

New orders use one store-wide sequence such as `ANNAM-00051`, `ANNAM-00052`,
`ANNAM-00053`. Website, manual and WhatsApp orders share it. It continues across
meal slots, delivery dates, calendar days and financial years.

On the first new order after upgrading, the counter starts after the number of
existing orders. If imported sequential references already exist, it starts above
the highest matching reference instead. Existing random/date references are kept
so customer messages, receipts and invoice snapshots retain their original order
reference. Old rows will continue showing their original number.

Order allocation and saving share a transaction and store lock. A failed booking
rolls its number back. Retrying the same booking returns its existing order.
Concurrent bookings receive separate consecutive numbers. Cancelling or deleting
an order does not rewind the saved counter. Invoice numbers and their configured
starting number remain a separate series, assigned when the invoice is issued.

Python applies `orders.0009_continuous_order_sequence` during deployment. Native
PHP adds `orders_ordersequence` through its additive schema upgrade; Render runs
this automatically. Manual PHP installations should run
`php bin/prepare-copy.php --confirm-test-copy` before serving updated files. Keep
the existing database. PostgreSQL-to-SQLite copies retain this counter, while
copies from an older schema initialize it from existing orders when needed.

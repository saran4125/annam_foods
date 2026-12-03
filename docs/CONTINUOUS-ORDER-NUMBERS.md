# Order numbers linked to invoices

Billed orders display a public reference matching their primary invoice sequence:
`AF/26-27/00053` → `ANNAM-00053`. This applies to existing billed orders through
an additive migration and to new website, manual and WhatsApp invoices as they
are issued. Order lists, order details, customer receipts, browser printing and
PDF downloads use the linked reference.

Orders without an invoice show a pending reference, such as `ANNAM-P00057`, until
the invoice is issued. The original booking reference remains stored unchanged
and searchable, alongside the linked invoice reference and pending reference.
Existing customer links, payment IDs and order IDs remain valid.

The linked reference is stored in `Order.invoice_order_no`. The original
`Order.order_no` retains the continuous booking counter introduced earlier.
Issued invoice JSON, financial amounts and payment histories are not rewritten
when existing order references are linked. A credit note retains its order's
primary-invoice reference rather than using the credit-note sequence.

If the same invoice sequence occurs again in another financial year, the later
reference includes its year, for example `ANNAM-27-28-00053`, to keep references
unique. Invoice numbers and the starting-number setting retain their normal
financial-year rules.

Python applies `orders.0010_invoice_linked_order_reference`, including the
existing-order update. PHP adds the field and unique index and fills existing
billed references through its normal additive schema preparation. Render runs
these upgrades automatically. Manual PHP installations should run
`php bin/prepare-copy.php --confirm-test-copy` before serving updated files.
Keep the existing database; do not replace it.

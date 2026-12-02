# Choose the invoice starting number

Open **Billing settings** from the billing portal or store management. The
**Starting / next invoice number** field shows the current next number as its
placeholder and previews the full invoice reference below it.

Enter a whole number, for example `100`, and save. The next issued invoice uses
`AF/26-27/00100` with the default prefix/format; following invoices use `00101`,
`00102`, etc. Settings do not issue an invoice or reserve an extra number.
Website, manual and WhatsApp invoices share the same bill counter in each store.

Leave the field blank when changing other business details to keep the counter.
Choose the current next number or a higher one. A settings page opened before
another invoice was issued cannot move the counter backwards. Invoice issuance
and settings changes share a database lock, and invalid updates roll back the
entire settings save. Existing invoices, payment updates, reprints and credit
note counters are unchanged.

The setting applies to the current April–March financial year, shown beside the
field. A new financial year normally starts at 1; set a different starting number
in that year's settings if needed. A form from the previous year must be reloaded.
PHP and Python use their respective databases, so configure each separately.

No database migration or reset is needed; the feature updates the existing
invoice-sequence table. Do not edit or replace existing invoice records.

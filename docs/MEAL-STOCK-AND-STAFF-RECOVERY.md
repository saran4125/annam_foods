# Meal stock and staff session recovery — 29 November 2026

An optional in_stock_override on the exact meal/date inventory bucket takes
precedence over the dish's legacy shared flag. Existing states are preserved
until staff explicitly set an override. Dated admin switches and edit forms
write that bucket only. Undated meal library edits do not change shared stock;
shop products retain their global switch. Counts/remaining quantities and other
meal dates are preserved. Menus, pricing, cart and order/manual-billing reservation
checks use the same effective state. Unclassified bookings must select a meal
when dated stock or quantity controls exist.

Staff CSRF failures never replay rejected POSTs. Stale staff login submissions
redirect to a fresh GET preserving a safe staff destination. Other rejected
staff forms show a staff-only recovery screen; customer recovery stays unchanged.
Both login forms are not cached. Authentication and CSRF checks remain enabled.

Validated with PostgreSQL tests and local browser actions in both versions:
Breakfast stock switch, unaffected Dinner/next-date stock, public sold-out label,
and missing-token admin/billing login recovery. PHP native tests run on SQLite
and PostgreSQL, including stock/quantity preservation and explicit legacy override.

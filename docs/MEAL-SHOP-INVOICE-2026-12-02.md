# Shop add-ons and order-specific invoice details

Shop products may accompany Breakfast, Lunch or Dinner in manual bookings and
website carts. Dinner still cannot share an order with Breakfast or Lunch.
Area coverage, minimum order, current prices and quantity limits still apply;
local delivery is charged once. PHP shop-first carts adopt the selected meal/date
without relabelling the shop lines.

Booking combination errors appear and receive focus in the booking summary.
Delivery-area validity is reserved for area, minimum and delivery-method errors.

Issued invoice lines now retain the ordered meal key. Browser/print and native
PDFs show Breakfast, Lunch or Dinner below the item; shop lines omit the label.
HSN/SAC text is hidden from these documents; stored codes and financial values
remain unchanged. Older invoices can read saved order-line meal metadata without
rewriting the invoice or looking up current product assignments.

Staff/customer invoice, summary and test-receipt downloads include a sanitized
order reference in the filename. Existing access controls remain in place.

Validation: full PostgreSQL suites (Python 746, PHP branch 546), PHP native suite
(105), and desktop/mobile browser checks of both booking scripts. The browser
check uses a locally rendered booking form supplied as BOOKING_TEST_HTML and
optional BOOKING_ASSETS for the PHP JS directory; it submits no real orders.

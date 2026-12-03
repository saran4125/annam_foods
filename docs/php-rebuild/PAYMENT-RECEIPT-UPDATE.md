# Order references follow invoice sequences — 3 December 2026

Existing and new billed orders now display the primary invoice sequence:
`AF/26-27/00053` → `ANNAM-00053`. The same reference appears in order lists,
order details, customer receipts and PDF downloads. Unissued bookings show a
pending reference until the bill is issued. Old booking references remain stored
and searchable, and existing customer links keep working. Issued financial
snapshots, amounts and payment records stay unchanged. Repeated invoice sequences
in another financial year receive a year-qualified order reference.

Render applies the additive field/index and existing-order update on startup.
Manual installations must run `php bin/prepare-copy.php --confirm-test-copy`
before serving the updated files. Keep the existing database.

---

# Continuous order numbers — 2 December 2026

New website, manual and WhatsApp orders share one sequence: `ANNAM-00051`,
`ANNAM-00052`, etc. It continues across dates and meals. The initial counter starts
after existing orders or above imported sequential references. Existing order
references and invoice snapshots are preserved. Retries keep the same reference;
failed orders roll their counter allocation back. Invoice numbering is separate.

Render applies the additive `orders_ordersequence` table automatically. Manual
installations must run `php bin/prepare-copy.php --confirm-test-copy` before
serving updated files. Keep the existing database; do not replace it. The SQLite
schema and export preserve the counter too.

---

# Choose the next invoice number — 2 December 2026

Billing settings now include **Starting / next invoice number**, with the current
next invoice preview. Enter `100` to start the next bill at `00100` under the
existing prefix/year format. All three order sources then increment normally.
Leave blank to keep the counter. Settings and issuance share a transaction lock;
backwards, duplicate, invalid and stale-year numbers are rejected atomically.
Existing invoices and credit-note counters remain unchanged. The setting applies
to the current financial year. No schema migration or database reset is needed.

---

# Category orders kept separate — 2 December 2026

Categories now have an independent **Order separately** toggle in the list and
edit form, default OFF. When ON, only products from that category (including
subcategories) can share an order. Other products remain orderable separately.
Website carts, final order creation and manual bookings enforce the rule; the
booking summary explains conflicts without marking the delivery area invalid.
Existing meal/date, delivery and stock rules continue to apply.

The additive schema update supports PostgreSQL and SQLite and preserves orders.
Render runs it on startup. For a manual installation, run
`php bin/prepare-copy.php --confirm-test-copy` before serving updated code.
Keep the existing database; do not replace it with a fresh sample.

---

# Shop add-ons, meal labels and download names — 2 December 2026

Shop products now accompany any meal in staff bookings and website carts,
including shop-first selection. Dinner remains separate from Breakfast/Lunch.
Area restrictions and minimums still apply, with one local delivery charge.
Combination errors focus the summary rather than marking pincode as invalid.

Invoices save and display each ordered meal below its product name. Shop products
have no meal label; HSN/SAC text is omitted in browser print and PDF downloads.
Old invoices can use their saved order-line meal metadata; stored financial
snapshots remain unchanged. Download filenames include the sanitized order number.

Validated with 546 PostgreSQL regressions, 105 native PHP checks and desktop/mobile
booking checks using the real form template and both versions of the scripts.

---

# Shipping address only on invoices — 2 December 2026

Removed the separate billing-address block from invoice screen/print layouts and
native PDF downloads. The shipping (or collection) details now use the available
space beside the order number and meal. Buyer GSTIN remains visible where saved.
Website order summaries share this layout. Stored addresses, issued invoice data,
amounts and payment status are unchanged.

---

# Separate PostgreSQL storage for PHP testing — 30 November 2026

Prepared an opt-in PostgreSQL startup path for an independent PHP test database.
The existing Render SQLite manifest is unchanged. This branch must not be deployed
until current test data is backed up and the dedicated Render connection is ready.
See POSTGRES-TEST-STORAGE.md for the cutover checklist and current limitations.

Startup preserves the database catalog marker across containers, refuses an
unknown existing database and refuses a temporary fallback. Provider calls remain
disabled. Uploaded media restores from database backups after container replacement.
A local fresh-container rehearsal preserved the order, invoice number, payment
state, stock count, admin login and exact uploaded image. Live Render setup and
any current SQLite-to-PostgreSQL data import remain pending.

---

# Full billing address and readable document spacing — 30 November 2026

Invoices and website summaries now print the actual billing address rather than
Same as shipping address. A separate saved billing address takes priority;
otherwise the shipping address is repeated with the saved name/contact details.
Address lines and country are rendered explicitly. Collection without an address
is labelled collection, without inventing missing details.

Increased line height, address/section spacing, item-cell padding and totals/payment
spacing in browser screen/print, Python ReportLab and PHP TCPDF. The usual three-item
example still fits one A4 page; longer invoices retain repeat headings and grouped
totals. Frozen addresses, issued values, numbers and payment state are not rewritten.

Validated address fallback/separate-address cases, privacy, native downloads,
mobile/desktop screen and print, one-page normal PDFs and multi-page long invoices.

---

# Website documents share the billing invoice layout — 30 November 2026

Website order summaries now use the billing document renderer: A4 header,
shipping/billing blocks, bold customer details, bordered Item/Quantity/Unit price/
Total columns, delivery in totals and the centred green COD badge. Removed the
old framed receipt and signatory layout. Frozen order totals and adjustments are
preserved; rendering a pending summary allocates no invoice or invoice number.
Issued invoice download/view links continue to use their immutable billing snapshot.
Old summary URLs switch to that numbered invoice once available, after the same
browser ownership and test-payment checks.

Validation: native PDFs in both versions fit the three-product example on one A4
page; Python summary screen/print pass mobile/desktop and one-page print checks.
Guest downloads stay private, issued COD documents remain unpaid, and stale summary
URLs resolve to the issued invoice rather than the old summary design.

---

# Explicit staff delivery choice and returning-customer area — 29 November 2026

Manual/WhatsApp booking starts with Select delivery area. Staff must select a
current local area, explicit collection/takeaway, or eligible outside-Chennai
courier delivery. Blank choices fail server validation instead of becoming free
collection. Local area selection supplies the pincode and current fee; the pincode
is read-only in the form, and posted pincode/fee values cannot replace area rules.
Minimums, active-area checks and meal restrictions remain enforced on save.

Phone lookup restores the saved customer name/address and exact active area,
including its pincode and current displayed fee. Stable area IDs survive renames;
unavailable or ambiguous saved areas require a fresh choice. Staff may change
areas and see a new charge. Earlier order snapshots remain unchanged.

Validation covers missing choice, explicit free collection, same-pincode areas,
current fee, authoritative pincode, minimums, meal restrictions, inactive saved
areas, tenant isolation, and returning-customer mobile/desktop booking flows.

---

# Record COD collection against its issued invoice — 29 November 2026

Existing COD invoice collection says Confirm payment received. The order page
keeps the receipt form alongside the existing invoice until payment is recorded.
Recording collection reuses the invoice and number without invoking issuance;
repeat submissions remain idempotent. Invoice download/print links remain visible.

Validated collection in both admin/billing portals, unchanged issued snapshots,
no additional invoice after repeated confirmation, and online-payment guards.

---

# Order controls by booking and payment type — 29 November 2026

Manual billing orders no longer display the staff status confirmation/cancellation
form; website orders retain it. Razorpay orders never expose manual payment
receipt controls, including before an intent exists. Provider-verified payment
continues to issue invoices automatically; existing invoice download/print actions
remain available. Python order details now include a direct PDF download link.
Cash/COD receipt controls still record actual collection separately.

Validation covers manual versus website controls, online orders without a payment
intent, and issued invoice actions. No financial or fulfilment records are rewritten.

---

# Remove invoice signature footer — 29 November 2026

Removed the computer-generated/no-signature sentence and its footer rules from
invoice screens, browser print and native PDFs. Native PDF page identifiers remain.

---

# Larger cash on delivery badge — 29 November 2026

Increased the centred green COD badge from 11px to 14px on screen/print and
from 9pt to 11pt in native PDFs, with more badge padding. Invoice values and
payment state are unchanged.

---

# Centred cash on delivery header — 29 November 2026

Unpaid COD invoices show Cash on delivery once in a green badge beneath the
invoice heading. Repeated COD and payment-pending wording below the totals is
removed in screen, print and native PDFs. Amount due, issued totals and payment
state remain unchanged; paid, refunded and credit-note labels are preserved.

Validated responsive screen layouts, one-page A4 print and native downloads in
both implementations, plus the full PostgreSQL suites and native SQLite/PG checks.

---

# A4 invoice matching the printed reference — 29 November 2026

Replaced the receipt-card invoice with a conventional A4 trade invoice: logo and
issued seller information, centred invoice heading, date/number at the right,
shipping/billing blocks, bordered Product/Quantity/Unit price/Total columns,
right-aligned totals, amount in words, bold payment status and FSSAI/footer.
Delivery is shown in the totals block. Original prices and bank details are not
invented: only existing frozen values may appear. Missing separate billing
addresses are labelled Same as shipping address. Zero GST rows stay hidden for
unregistered sellers; registered tax details and credits remain available.

The Python ReportLab and PHP TCPDF endpoints now use this hierarchy too.
Downloads use the authenticated native PDF instead of a canvas screenshot.
Invoice numbers, issued monetary snapshots and payment status are preserved.
Totals/payment/due are kept together; long item tables repeat their headings.

Validation: the three-product 589.98 COD example fits one A4 page in native PDFs
and browser print for both versions, with logo and all amounts. A 60-row browser
print retains every item over four pages and keeps total/due together. Mobile,
tablet and desktop checks pass. Validation: 727 Python main tests, 546 PHP-branch
Python tests, and 101 native tests on each of SQLite and PostgreSQL.

---

# One-button cash on delivery invoice — 29 November 2026

Billing orders now have one Generate cash on delivery invoice action. It chooses
COD and issues the unpaid invoice in one transaction, then returns to the order
with View/print and Download invoice PDF links. Existing invoices are reused;
retries never allocate a second number. Real collection remains a separate,
collapsed Record payment received action. Online/test, paid-without-invoice,
refunded and cancelled orders cannot be converted to unpaid COD.

Older orders with no pricing snapshot retain their exact agreed total when it
matches their item/delivery sum, regardless of a later whole-rupee rounding
preference. This fixes the 589.98-to-590.00 legacy mismatch without changing the
order, bypassing tax/total validation or rewriting issued invoices. Explicit
pricing snapshots remain enforced. Failed issuance rolls back the COD selection.

Validation: 725 Python main tests; 546 PHP branch Python tests; native SQLite and
PostgreSQL 100 tests each. Actual browser checks in both versions cover one-click
generation, pending payment, exact 589.98 total, PDF download and repeat requests
at mobile/tablet/desktop widths.

---

# Bill readability, invoice lists, stock and photo recovery — 29 November 2026

Customer name/address, product description, quantity and payment state are larger
and bold in printed/browser bills and downloaded PDFs. Management orders now
show primary invoice numbers and open/print links. Management and billing lists
support invoice search and numerical sequence sorting, with unissued orders last.
Credit notes stay separate; issued numbers and financial snapshots never change.

Active zero-stock shop items remain visible with Out of stock labels and no Add
control. Positive restocks restore ordering when other availability rules allow.
Meals retain their independent date/meal stock. Checkout and staff billing still
reject insufficient stock atomically.

New public uploads have immutable tenant paths and database recovery copies.
Startup preserves referenced older public files and restores missing backups;
public requests can restore the exact same photo after a media-disk loss.
Python retains the same guarantee in its existing database backup model.
Older images already lost without a backup/original still need re-uploading.

Hosting limitation: render.yaml is a free PHP preview with BOTH SQLite and media
under /tmp/annam-php-preview. Replacing that container resets both. Image backups
cannot survive loss of the database itself. Persistent storage must be configured
before treating the PHP preview as a durable store. No paid plan was enabled.

Validation: 718 Python main tests, 546 PHP-branch Python tests and 99 native PHP
tests on each of SQLite/PostgreSQL; fresh disposable PHP preview boot; local browser checks for invoice sorting/print/PDF sizes, zero-to-positive
stock and actual staff uploads recovered after deleting their media files.

---

# One pincode, multiple area rows — 29 November 2026

Delivery-area creation now accepts one pincode and multiple named area rows with
individual fees, minimum orders, meal coverage and delivering switches. Add or
remove unsaved rows with the form controls; saved areas can be disabled. Editing
any existing area opens all areas for that pincode and retains their IDs.

A single transaction validates/saves the whole submission. Duplicate area names,
invalid fees and IDs outside the current tenant/pincode are rejected. Existing
checkout area selection and pricing use the same saved records; no migration or
historical order changes are required.

Validation: Python 715 tests; PHP branch Python 546 tests; native SQLite and
PostgreSQL 97 behavioural tests each. Browser checks in both versions at 390,
768 and 1440 pixels cover add/remove, multi-fee save and grouped editing.

---

# Categorized sales reports — 29 November 2026

Selected-period reports now show total matching orders, item quantities, unique
products and item value, followed by Breakfast, Lunch, Dinner and Shop cards
with visual value-share bars. Expand each category for its product breakdown.
Unknown historical categories remain visible under Other / review.

Unpaid manual orders are included. Combined orders count once within each
category; category counts cannot be added together. Item values exclude delivery
and order-level tax. Existing filters, daily sales and CSV exports are preserved.

Validation: Python 711 tests; PHP branch Python 546 tests; native PHP SQLite and
PostgreSQL 96 behavioural tests each; mobile, tablet and desktop browser checks
for cards, expandable tables, overflow and CSV downloads in both versions.

---

# Separate meal/date stock and staff recovery — 29 November 2026

Dated meal stock switches now write an independent inventory-bucket override.
Breakfast, Lunch, Dinner and future dates stay separate for a shared dish.
Quantity controls are preserved. Cart, booking and reservation checks respect
that exact state, including overrides of the old global flag. Undated library
switches direct staff to choose a date; shop stock remains global.

Expired staff login POSTs safely redirect to a fresh staff GET, retaining a safe
staff destination. Other rejected staff submissions show staff recovery without
customer cart/navigation copy. CSRF/authentication checks remain enforced.

Validation: native SQLite/PostgreSQL stock tests; browser tests for actual stock
switches, Dinner/next-day independence, sold-out display and stale admin/billing
sign-ins in PHP and Python. Full branch Python suites are also required.

---

# Sold-out dishes stay visible — 28 November 2026

Home meal previews and customer menus use the published date menu: active,
selected dishes remain visible with an Out of stock label when stock is off,
tracked quantity is zero or a daily limit is exhausted. Their ordering controls
are absent. Removed/archived rows remain hidden. Dated quantities remain separate
for today/tomorrow; strict cart/order checks are unchanged. Scheduled card links
keep the meal/date context rather than linking sold-out dishes to a 404 page.

Validation: native SQLite/PostgreSQL tests, full Python branch checks and local
Chromium checks on home plus today's/tomorrow's menus at desktop/mobile widths.
Matching Python main changes use the same published-versus-orderable distinction.

---

# Automatic numbered positions — 26 November 2026

Display order now inserts at a unique numbered position and shifts the other
dishes automatically. Moving down closes the old gap. Breakfast, Lunch, Dinner
and Shop are independent lists; a shared dish keeps its other meal positions.
The additive display_positions map supersedes duplicate-number timestamp ties.
Existing sort values remain a fallback until an explicit save normalizes the
lists. Changes use a store transaction/lock; failed saves roll back every shift.
Stock/order updates do not reorder dishes. Browser tests confirm shifted form
numbers and customer order in both versions; native tests cover insertion,
moving both ways, separate meal positions and rollback on both databases.

---

# Equal display-order numbers — 26 November 2026

For dishes/products with the same numeric Display order, the most recently saved
number wins. Re-saving rank 1 moves that dish ahead of other rank-1 dishes. Lower
numbers still precede higher numbers. A dedicated sort_priority value is changed
only by an explicit Display order submission, never by stock/order updates.
Existing records retain a stable fallback until their display order is saved.
The additive schema upgrade supports both SQLite and PostgreSQL; Python main
has the matching Django migration, ordering and form behavior.

---

# Display order consistency — 26 November 2026

Saved item order now takes priority over category position. Equal ranks use
name and unique ID so pagination stays stable. Category positions respect their
saved order, including the four starter categories. Partial edits preserve rank.
Home favourites stay grouped first, with numeric order inside each group rather
than photo priority. Python also includes favourites beyond the first 60 items
and includes all shop categories in the default Shop shelf.

Validation: PHP SQLite and PostgreSQL native suites (91 checks); Python full
PostgreSQL suite; local browser checks of both shop sort modes and Python's dated
Breakfast edit followed by admin/customer menu reload. The reported Breakfast
save failure could not be reproduced locally; its complete flow is now covered.

---

# COD invoice address and wording — 26 November 2026

Issued invoices now show saved address lines even for collection bookings.
Unsettled COD documents say Cash on delivery and retain their amount due;
manual/online unpaid and paid/refunded states keep their own labels. Financial
snapshots, numbers and payment flags are unchanged. Browser export fetches only
the authorized receipt markup into an isolated print frame, so it also works
with Django's unchanged frame protections. Native PDF includes the same address
and COD wording. Matching fixes and rebuilt features are ported to Python main.

---

# Repeat checkout addresses and delivery refresh — 25 November 2026

The same signed guest browser can reuse its latest placed-order address for
an exact Indian pincode. Other pincodes need their own address. Only this
browser's tenant-scoped orders are searched; there is no public lookup by
phone or pincode. The signed guest cookie lasts 30 days. Address fields remain
editable, and saved area IDs/payment methods are never restored automatically.

Changing pincode clears address fields, area choice, delivery estimate and
continuation state immediately. A fresh scoped delivery check enables review
only when eligible; multiple areas require a new selection. Stale responses
cannot replace newer results. Review and placement independently revalidate
coverage, area and totals; a charge change after review requires another review.

Verified an actual local repeat order, address restoration after session loss,
browser/tenant isolation, changed pincode and area charges, unsupported pincode,
mobile layout and final charge-change rejection. PHP behavioral checks: 89.

Also added the requested left/right arrows to Shop category tabs. Arrows scroll
the category strip and disable at its edges; touch scrolling remains available.

---

# Fresh preview startup fix — 25 November 2026

Removed the retired Snacks slot creation from the Render fresh-catalog seed.
The previous deployment rejected that seed through the new meal-time validator
before Apache could start. Existing databases are still preserved on startup. Health checks include the
public Render commit SHA when available, so deployment success can be verified
without confusing an older healthy deployment with the new release.

---

# Remove Snacks meal time — 25 November 2026

Removed the legacy Snacks slot from meal-time management and active meal
selectors, and removed Snacks from delivery-area meal checkboxes. New Snacks
meal times are rejected. Existing slot rows remain for historical order and
schedule references; shop snack products and historical invoices are unchanged.

---

# Clear catalog pagination — 25 November 2026

Dishes & products and category item lists now show Page X of Y, an orange
current-page highlight, Previous/Next arrow links, and ellipses between skipped
pages. Boundary arrows are disabled, and navigation preserves active filters.
Controls wrap on small screens and identify the current page for screen readers.

---

# Exact main-branch receipt layout — 25 November 2026

Copied `static/css/receipt.css` unchanged from Python main commit
`87239dd44df9d3b64c50e22895e376b8c164fcdf`, and translated
`templates/billing/_invoice_body.html` directly into PHP. The presentation
adapter preserves frozen invoice values and matches Python address, payment,
discount, tax, delivery-note and two-decimal amount formatting.

Normal browser Download PDF links now export the authorized invoice's actual
DOM using the copied print rules. Print / Save PDF uses the browser's print
renderer. The browser download is an image-based A4 PDF; print retains text.
The existing authenticated server PDF remains the no-JavaScript/error fallback
and uses its separate TCPDF renderer. No order, payment, numbering or invoice
snapshot data is rewritten by this presentation update.

Validated identical receipt pixels against the main Django template at 900px,
390px and A4 print widths, plus an authenticated one-page PDF download. Full
PostgreSQL reference suite: 546 passed. PHP behavioral checks: 88 passed.

The export dependency is locally bundled html2pdf.js 0.14.0 (MIT), from the
npm package of that exact version; license is retained in
`php-app/resources/vendor/html2pdf/LICENSE`. No invoice is sent to an external
PDF service.

---

# Four-category item library — 25 November 2026

Categories starts with Breakfast, Lunch, Dinner and Shop, with custom categories
still available under Custom categories. Main categories opens with the four
defaults only. Missing defaults are added once; existing categories and data
are kept. Categories shows the whole item library; Dishes & products manages
meal/date availability and stock.

Create a meal dish once and choose any combination of Breakfast, Lunch and
Dinner. The same dish appears in those libraries and daily pickers. Shop opens
the Shop products form. Master assignment does not publish a menu or rewrite
saved schedules. Billing uses the same meal assignments. Existing stock,
photos, product tags, orders and bill snapshots are preserved.

Validation: 87 PHP checks on SQLite and PostgreSQL, 546 reference tests, and
browser checks for the four defaults, a shared three-meal item, billing groups,
independent Breakfast/Lunch daily selections and desktop/mobile forms.

Merge code while keeping the existing database, configuration and media.
See MANAGEMENT-PARITY.md for the client workflow.

---

# Shop control spacing — 25 November 2026

Category tabs now have a 24px gap above the search/sort controls, with 32px
between those controls and the product grid. Mobile uses 18px and 24px gaps.
The change is scoped to shop/category pages; category scrolling, searching,
sorting and product ordering remain unchanged.

---

# Confirmation page parity refinements — 25 November 2026

Confirmation now uses Awaiting payment for pending orders, the reference
1.55:1 columns and spacing, compact payment copy and paired View/Download
actions. Checkout navigation matches Home / Daily menu / Shop; About us remains
available on the other storefront pages. Custom payment instructions appear
once. Payment-awaiting prompts disappear when live receipt updates report paid,
refunded or cancelled state.

Unissued orders have View order summary and an orange Download order summary
PDF action. The preview is an inline PDF with the same browser ownership checks
as the download. When an invoice is issued, polling swaps the summary actions
for View invoice / Download invoice PDF. No invoice is allocated by viewing.
Desktop/mobile checks cover both action states, payment updates, column widths,
summary PDF preview and denial from another browser.

---

# Branded recovery pages — 25 November 2026

Session-expired and other error pages now use the website logo, warm cream
background, display typography, rounded card and orange primary action. Checkout
session errors offer Return to checkout and View cart via safe GET links, with
a reminder to check an existing recent order before placing another one.
Management/billing session errors return to their own login. Not-found pages
link back to the menu. CSRF checks, status codes and escaped messages remain.

The fallback does not depend on a working database: its logo is embedded from
the bundled brand file. Desktop/mobile checks cover the 403 session response,
404 response, loaded logo, recovery links and horizontal overflow.

---

# Three checkout pages matched to Python — 25 November 2026

Delivery details now use the same field order, full-width street/locality,
helper card and estimated-total panel as the reference. Review uses the same
item lines, delivery-address section, final-total card and fixed Place order
action. Edit delivery details restores this browser's unexpired review values.
Order received shares the item/address layout and total card, with truthful
payment state, existing receipt actions and a Contact the kitchen link.

Shared delivery-area selection, server-side repricing, payment verification,
invoice availability and recent-order ownership remain in effect. Unissued
orders offer an order summary; the design does not mark pending orders paid.
Desktop/mobile browser checks covered details, review, edit/back, place order,
confirmation and recent-order access without horizontal overflow.

---

# Recent order in the empty cart — 25 November 2026

The PHP empty cart shows Your recent order with its order number, order and
payment status, items, total and receipt link, matching the Python storefront.
The lookup supports both signed PHP guest identity and a verified migrated
Django browser session, scoped to the current store. Other browsers cannot
view the order. The signed guest cookie also restores access after PHP session
expiry; no customer login is required.

Orders from the separate Python deployment do not automatically transfer to
PHP. The order must exist in this site's database and belong to the current
browser. Erasing temporary preview storage also removes its order history.

---

# Downloaded PDF receipt design — 25 November 2026

Server-generated invoice and order-summary PDFs now share the receipt design
from the Python bill: rounded outer border, compact seller and customer details,
subtle separators, item detail lines, a highlighted total and centred footer.
The Download PDF action uses this design without requiring browser print.

Unissued orders remain labelled Order summary / not a tax invoice. Issued bills
use immutable invoice snapshots and the current paid, unpaid or refunded state;
this layout change does not issue bills, allocate numbers or mark orders paid.
Long orders continue onto framed pages. Simulated-payment receipts remain
clearly marked TEST and do not become invoices.

---

# Category deletion — 25 November 2026

Categories now show a Delete icon beside Edit. The confirmation screen explains
that products are kept without a category and child categories become separate
categories. Cancel keeps everything unchanged. Only a confirmed, CSRF-protected
POST deletes the category; all updates are scoped to the signed-in store.
Products, inventory balances, saved daily menus and order/bill snapshots remain.

---

# Simpler dish and shop forms — 25 November 2026

Removed Verified pack size and Internal review notes from meal and shop
add/edit forms. Existing stored values are preserved when saving other details.
This is a code update; keep the existing database, configuration and media.

---

# Compact form toggles — 25 November 2026

Switch, label and On/Off state now stay together in a compact control across
management and billing forms. Long labels wrap within the available space;
controls retain a minimum 46px height. Daily-menu dish cards keep their name
and price columns. Checkbox submission and stored settings are unchanged.

Upload the code-only Hostinger update while preserving the existing database,
.env, installation.json and uploaded media. Asset URLs include content hashes,
so browsers request the new CSS after upload. No live deployment is included.

Checked 29 visible switches at both desktop and mobile widths across resource,
store, checkout, payment, report and billing forms, including click behaviour
and horizontal overflow. All 546 PostgreSQL reference tests passed.

---

# Optional quantity tracking — 23 November 2026

Quantity tracking is off by default. Open the Quantity control for any dish or
shop item, turn it on, and set the available quantity or add stock. Shop stock
is shared; meals use the selected meal/date. Manual bills without a delivery
date use today. Saved orders reserve once, unpaid orders included. Payment and
invoice actions do not deduct again; cancellations restore once. At zero,
ordering stops until stock is added.

Merge the code-only Hostinger update. Inventory tables are added automatically;
keep the existing SQLite database, installation.json, .env and uploaded media.
Do not replace the database or rerun demo seeding. No live deployment is included.

Validation: 81 PHP behavioural checks on SQLite and PostgreSQL, concurrent
last-unit/retry/invoice checks,
desktop/mobile quantity-editor checks and all 546 PostgreSQL reference tests.
See MANAGEMENT-PARITY.md for the flow.

---

# Checkout areas sharing a pincode — 23 November 2026

One matching delivery area is automatic. When a pincode covers multiple active
areas serving the cart's meals, checkout asks the customer to choose and shows
each charge. The chosen fee and estimated total update automatically. Changing
the pincode clears the previous area. Final review validates the selection and
prices again on the server, including with JavaScript disabled.

In Delivery areas, create each area as a separate entry with the same pincode
and its own name, charge, minimum and supported meals. No schema migration or
replacement database is required. Preserve database, configuration and media
when merging this Hostinger code update.

75 PHP checks and 546 reference tests passed, plus desktop/mobile and no-JS
browser acceptance of the two different fees and final review totals.

---

# Persistent stock update — 23 November 2026

The latest saved product stock value is preserved when editing other product
details. Explicit stock changes remain supported; no product is forced to a
hardcoded default.

For Hostinger, merge this code-only update into the existing installation. Keep
annam-private/storage/annam.sqlite, installation.json, .env and uploaded media.
Do not upload a replacement demo database or rerun catalog seeding.

Optional Render persistence support now requires a real mounted /var/data disk
and PREVIEW_DATA_ROOT=/var/data/annam-php-preview. Existing databases are preserved
and missing initialized databases refuse demo reseeding. The FREE preview still
has ephemeral storage; this release does not purchase or attach a disk. Back up
and restore the current database before moving it. Hostinger remains the chosen
permanent destination.

Verified: latest true/false states survived replacement of a disposable container
using the same persistent volume, later updates survived restart, and missing
databases were not reseeded. 74 PHP checks and 546 reference tests passed.

---

# Checkout and document layout polish — 20 November 2026

Aligned checkout inputs, full-width payment selector, tablet/mobile layout and
non-overlapping floating controls. Pending-order PDFs now use the branded bill
layout with logo, customer/delivery details, items, totals, amount in words and
seller footer; they remain clearly marked pending and not a tax invoice.
Legacy and transparent bundled logos now embed correctly in PDF downloads even
without optional image extensions. Existing invoice/payment records are preserved.
Apply the code-only update while keeping database, configuration and media.

---

# Customer invoice section — 20 November 2026

Confirmation pages now always show an Invoice & receipt section. Pending orders
can download a clearly labelled non-invoice order summary. Staff-issued unpaid
bills are available as invoice PDF downloads too. Payment remains pending until
collection/capture is confirmed. No invoice is invented for test/unpaid orders.
Preserve database, private configuration and uploaded media during updates.

---

# Checkout inline validation — 20 November 2026

Invalid phone numbers and delivery details now keep the customer on checkout
with their entered details and a visible error. Correcting the error allows
review without refilling the form. Includes mobile-number format guidance.
Preserve existing database/configuration/media when applying this code update.

---

# Checkout delivery-field update — 20 November 2026

Removes the delivery-area dropdown from customer checkout. Pincode-based delivery
validation remains, with any same-pincode area selected in the cart retained.
Preserve the existing database, installation configuration and media on upload.

---

# Quantity buttons and preview checkout — 20 November 2026

Fixes invisible +/- symbols by restoring the reference stepper contrast. Render
preview checkout now explicitly uses labelled TEST / temporary manual payment,
so its review action can be tested while all payment/message providers stay off.
The preview flag is configured only by the guarded Render initializer; uploading
this Hostinger update does not enable temporary payments on a production store.
For real online orders, configure the enabled LIVE payment connection as usual.
Preserve existing Hostinger database, installation configuration and media.

---

# Cart layout update — 19 November 2026

Includes the Python reference cart layout: compact dish rows, +/- quantities,
meal/date context, pincode panel, delivery notes, separate totals and full-width
checkout action. Auto pincode validation and saved meal delivery after quantity
updates are retained. Includes the category, stock and billing changes below.
Apply this code-only update to the existing Hostinger installation; preserve
the database, private configuration, installation.json and uploaded media.
The Render preview is intentionally not redeployed because its temporary
database would reset.

---

# Hostinger category and stock update — 19 November 2026

This code update simplifies categories to one unfiltered item list, automatically
uses a dish photo when a category has no artwork, removes the category photo
upload field, and makes repeated stock submissions keep the requested state.
It includes all earlier billing and management changes listed below.

For an existing Hostinger installation, back up then merge `annam-private/`
and `public_html/assets/` into the matching folders. Preserve the existing
SQLite database, installation.json, .env, media and other runtime files.
No database/owner configuration replacement or stock reset is required.
Clear PHP OPcache/restart PHP and refresh management pages after uploading.
This is an update package; it does not include a first-install database or media.

The free Render preview uses temporary /tmp SQLite. Redeploying it recreates its
data; this code change cannot make free Render storage persistent. This release
is prepared on a separate Hostinger branch to avoid triggering that redeploy.
Hostinger keeps the database under annam-private/storage on persistent hosting.

Validation: 72 PHP behavior checks, 546 PostgreSQL reference tests, and local
Chromium desktop/mobile category/photo/repeated-stock/form checks passed.

---

# Payment and customer invoice update

Python main: customer invoice links now work for manual paid orders too, with
private PDF downloads, receipt refresh and a same-browser recent-order link.

PHP: live-only normal checkout; separate test/manual switch; unpaid online status
guards; verified capture confirmation; immediate website invoices; actual PDF
attachments and automatic refresh/download with manual fallback. Test captures
create TEST receipts without real invoice numbers. Receipt and checkout layouts,
orders filters/status badges, resource tables and short-screen header behavior
are updated.

The two ZIPs are code-only. Neither replaces any database, customer/order data,
`.env`, installation configuration, setup credentials, uploaded media or sessions.

For a repository layout, merge `php-app/` source into the existing application.
For split hosting, merge `annam-private/` and `public_html/assets/` from the update
ZIP into the matching directories. Keep the existing entry point, private config,
installation state, database and media. Include `resources/vendor/tcpdf` in full,
including `.z` fonts and licenses. Restart PHP or clear OPcache after upload.

Set the temporary test switch off for real customers. Configure enabled LIVE
Razorpay and `PAYMENTS_ENABLED=1`; checkout is unavailable until both are ready.
Existing unpaid orders remain retryable; do not ask a paid customer to pay again.

Git push does not deploy PHP to EC2. Actual Razorpay charges and live provider
credentials were not verified. Use staging before separately deploying the code.

Verification on disposable databases: Python main 668 PostgreSQL tests; PHP
branch 546 PostgreSQL tests; 58 PHP behavioral checks; PHP lint; SQLite contract,
concurrent stock/order/invoice allocation and encrypted recovery checks. Browser
checks covered management/mobile layouts, 1280×720 checkout, manual confirmation
polling, one automatic invoice download, same-browser recent-order navigation,
foreign-browser denial, mocked signed capture, bad signatures, TEST PDF download
and absence of financial invoices for test capture. PDF text was extracted and
checked. These checks used simulated provider evidence, never real charges.

Recent-order follow-up: the empty cart now displays the last order's items,
quantities, total, fulfilment/payment status and receipt link. A separate signed
HttpOnly guest cookie retains access for 30 days across browser restarts and PHP
session cleanup, without extending staff logins. Clearing cookies or switching
browsers removes guest access. Verified using a real Chromium close/reopen with
the PHP session cookie removed; another browser remained denied. PHP behavioral
suite now includes 59 checks.

## Complete PHP UI package — 18 November 2026

Includes the management-panel login, sidebar, dashboard, catalog/menu editor,
orders and order details, reports, resource lists and settings UI, together with
all PHP payment/receipt/PDF and persistent recent-order work above. The latest
meal-pincode auto-check and navigation-blanking fix are now ported from Python.
Checkout keeps Review & place order and the final confirmation/payment action
visible on short desktop and mobile screens. Checked pincodes prefill checkout.

The source ZIP is the complete PHP application code. The update ZIP supplies
private code under annam-private/ and public assets under public_html/assets/.
Neither archive contains a live database, .env, installation state, account/order
records, uploaded media, fixture routers or credentials. Keep all those existing
installation files when applying the update. This is not an EC2 deployment.

Pending policy, not included: removing the courier-enabled/configuration blocker
for Tamil Nadu shop products was analyzed but has not yet been implemented.
Normal online checkout still requires configured live Razorpay; temporary test
checkout stays separate. Do not interpret this package as live provider acceptance.

18 November package validation: 546 PostgreSQL regression tests, 59 PHP behavior
checks and PHP lint passed. Management UI browser checks covered login, sidebar,
dashboard, catalog, menu editor, orders, reports, settings, desktop/mobile layout
and navigation. New checkout browser checks covered automatic/invalid meal
pincodes, manual retry without document navigation, saved pincode prefill, fixed
review/place actions and disposable desktop/mobile orders. No live payment or
production order was used for these package checks.

## Health Mix homepage artwork fix — 18 November 2026

The Health Mix section now restores its reviewed image when the imported section
has no artwork. Published owner artwork and existing local product photos take
precedence. The fallback photo is shipped as public_html/assets/health-mix.jpg
in the update ZIP (php-app/public/assets/health-mix.jpg in the source ZIP), so it
works without replacing or restoring any uploaded-media folder or database.
The 17-ingredient heading and responsive image dimensions match Python. A generic
spotlight without a suitable image uses one column instead of a blank grid area.
Both archives retain all prior management-panel, payment, invoice and checkout
updates. Apply the private code and public assets together; clear PHP OPcache.

## Staff booking category selection fix — 18 November 2026

The duplicate category selection is removed for PHP booking items assigned to a
single meal (and shop items, which already belong to Snacks). Their existing
category is carried automatically; multi-meal/unknown items retain an explicit
choice so no fulfilment category is guessed. Server assignment checks remain.
Python's searchable item picker now records the chosen meal directly, including
multi-meal choices, and no longer renders the second required Food category field.
Validation: Python 671 tests; PHP branch 546 tests; 60 PHP checks; desktop/mobile
Python picker and PHP booking browser checks, including successful test bookings.
Both ZIPs retain the Health Mix artwork and all prior management UI fixes.

## Dedicated billing portal and payment not received — 18 November 2026

PHP no longer redirects the billing portal into general management. It now has
Python-style dedicated overview/source lists, searchable meal picker and booking,
saved customer lookup, shared billing settings, payment/order detail, provider
status/refund controls, bill printing and real PDF downloads. Search, payment
filters, pagination and desktop/mobile layouts are covered by browser checks.
The portal reuses the existing tenant-scoped services and staff accounts.

Manual and WhatsApp bookings can select Payment not received / collect on
delivery or record that choice on an unpaid order. Delivery, including Delivered,
does not mark payment received. After collection, staff explicitly confirm the
full amount and issue exactly one immutable bill. Paid/refunded/invoiced orders
cannot be reverted to unpaid; online website payments cannot use this action.

Read BILLING-PORTAL.md inside either ZIP for the route/workflow parity matrix.
The Python change passed 673 PostgreSQL tests; the PHP branch passed 546
PostgreSQL reference tests and 62 PHP behavioral checks. Desktop/mobile browser
checks completed both portals' booking -> collect later -> delivered/unpaid ->
confirm actual collection -> bill flow, including PDF, CSRF and filtering checks.
No production order, payment or database record was used for these checks.
All previous management UI, Health Mix image, checkout, receipts and recent-order
updates remain included. The separate shop/courier policy change remains pending.

## Website billing collection visibility correction — 18 November 2026

The screenshot reported a Website order, which the earlier source-based check
excluded. Existing website orders arranged for manual payment now have Payment
not received / collect on delivery too. Actual online modes/provider intents
cannot be manually collected or settled, even if the provider intent is missing;
those orders instead show a clear read-only Payment not received status.
Normal checkout's payment choices and configuration are unchanged.

Validation: Python full suite 675 passed plus 17 billing-focused checks; PHP
reference suite 546 passed and 63 PHP business checks passed. Browser checks
verified manual-payment website collection visibility and online protection on
both portals at desktop/mobile sizes. Both ZIPs retain all previous changes.

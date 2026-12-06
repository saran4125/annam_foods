# Annam Foods PHP — Hostinger test-site fixes

Date: 6 December 2026
Audience: Developer maintaining the PHP ZIP already installed on Hostinger
Scope: Two requested fixes. This document is a handoff specification; it does not apply code or deploy changes.

## 1. Product display order must be independent within each category

### Reported problem

The owner opens a category, edits a product, sets Display order to 1, 2, 3, etc., and saves. Most categories appear correct, but Vathal & Vadagams does not keep the expected sequence after reopening or editing other products.

Expected example: In Vathal & Vadagams, moving Product C to position 2 should produce A, C, B, D. Reopening the category and edit form must retain that sequence. Editing a product in Podi must not change it.

### Findings from the reviewed PHP source

- `php-app/src/DisplayOrder.php` currently maintains positions for Breakfast, Lunch, Dinner and one shared Shop list. Custom categories do not have independent position lists.
- `move()` renumbers the shared Shop list when a shop product is saved. A position of 2 therefore refers to the whole Shop list rather than the selected custom category.
- `php-app/views/resource-edit.php` falls back to the Shop position when the category is not one of the main groups.
- `php-app/src/ParityRoutes.php` passes custom-category listings to `Store::pageItems()` without a category ordering group.
- `php-app/src/Store.php` can consequently use the legacy `sort` field for the custom-category list while the editor reads `display_positions.shop`.
- `PublicCatalog.php` also has a related-products sort using the legacy field. Review every category-facing listing so save and display use a consistent rule.

These are source-level findings. Confirm the installed Hostinger files match this implementation and reproduce against its current catalog before changing data. The exact affected live products were not inspected.

### Required implementation

1. Carry the category context from the category product list into the edit form and POST save. Validate the category and product membership server-side, within the current store.
2. Save an independent position for each product/category membership. Use a namespaced key such as `category:123` in the existing position map, or a membership table with a position column. Do not store only one global product position.
3. Preserve the existing Breakfast, Lunch, Dinner and overall Shop ordering separately. A custom-category move must not overwrite any of those positions or another category's positions.
4. Insert the moved product at its requested position and shift its category peers to create a consecutive 1..N sequence. Include hidden/out-of-stock members in the saved sequence; search filters and pagination must not redefine membership.
5. If a product belongs to multiple categories, retain separate positions in each. Use the same category-family/membership rules as the category listing, including explicitly assigned items.
6. Perform moves in a transaction with a suitable store/category lock for the actual Hostinger database backend. Concurrent edits must not leave duplicate or missing positions.
7. Use one shared position resolver for the edit form, admin category listing and customer category listing. Sort before pagination; add a stable product-ID tie-breaker.
8. For existing categories without saved category positions, initialize deterministically from their existing displayed sequence. Do not renumber orders, invoices or alter prices, stock, availability or category membership.
9. Validate positions as positive integers. Handle a position beyond the category size consistently, preferably by placing the product last. Display a helpful error for invalid input.
10. Category pages using the default display order must follow these positions. Explicit customer sorting by price/name can continue to override display order. Changing stock status, name or price alone must not move a product unexpectedly.

### PHP source locations to inspect

Paths below refer to the source repository. In the hosting ZIP, `php-app/src` maps to `annam-private/src`, `php-app/views` to `annam-private/views`, and `php-app/public/assets` to `public_html/assets`.

- `php-app/src/DisplayOrder.php`: group resolution, position lookup and transactional moves.
- `php-app/src/Resources.php`: product save and display-order invocation.
- `php-app/views/resource-edit.php`: current position and category context.
- `php-app/src/ParityRoutes.php`: category list/edit route context.
- `php-app/src/Store.php`: category query ordering and pagination.
- `php-app/src/Application.php` and `php-app/src/PublicCatalog.php`: customer catalog ordering consumers.
- Category membership helpers in `php-app/src/Catalog.php`.

Do not interpolate an unvalidated request value into SQL or a JSON path. Use validated identifiers and bound parameters.

### Acceptance checks

- In Vathal & Vadagams, move the last product to 2; save, reload, reopen its edit form, and confirm position 2 everywhere.
- Move products to 1, a middle position, and the last position. Confirm peers shift without duplicates.
- Edit or reorder a Podi product; Vathal & Vadagams must remain unchanged.
- Put one product in two categories and verify moving it in one does not reorder the other.
- Confirm Breakfast, Lunch, Dinner and overall Shop retain their own existing order.
- Test categories spanning multiple pages; no missing or repeated products across pages.
- Test hidden and out-of-stock products, filtered admin lists, and explicit customer price/name sorting.
- Save a name/price/stock change without changing the position; category order must remain stable.
- Test two simultaneous reorder requests using the database backend installed on Hostinger.

## 2. Make the Out of stock badge clearly visible

### Reported problem

The current small grey text on a pale background blends into the cream product card, making the stock state easy to miss.

### Requested appearance

| Property | Value |
| --- | --- |
| Text | Out of stock |
| Text colour | Dark red `#B91C1C` |
| Background | Light red `#FEE2E2` |
| Border | `1px solid #FCA5A5` |
| Font weight | `700` (bold) |
| Font size | At least `14px` |
| Line height | `1.4` |
| Padding | Approximately `6px 12px` |

Suggested CSS; adapt the selector to the real product-card markup:

```css
.stock-badge--out {
  color: #B91C1C;
  background-color: #FEE2E2;
  border: 1px solid #FCA5A5;
  font-size: 14px;
  font-weight: 700;
  line-height: 1.4;
  padding: 6px 12px;
  border-radius: 999px;
  display: inline-flex;
  align-items: center;
}
```

Do not apply reduced opacity to the badge or a parent containing it. Keep the words visible so the state is understandable without relying on colour. If this is rendered inside a disabled control, override any disabled styling that makes the label faint, while preserving the disabled purchase behaviour.

### Required coverage and checks

- Apply consistently to daily meal cards, shop/category cards, related products and product details wherever Out of stock is shown.
- Use the existing server-side availability/quantity logic. This is a presentation change; do not change stock values or allow unavailable items to be purchased.
- Confirm tracked quantity 0 still shows Out of stock, and restoring available quantity shows the correct purchase action under existing availability rules.
- Check desktop and mobile widths (including 360px and 390px): no badge clipping, overlap with price, or broken card alignment.

## Hostinger update and handover

1. Back up the current database, private configuration and uploaded media.
2. Reproduce the problem on the installed test site and note the affected product IDs and category ID.
3. Implement the changes in source, with meaningful regression tests for category isolation and saved/reopened ordering. Run the project's required checks, plus PHP tests on the actual database engine used by Hostinger.
4. If a schema migration is chosen, include a versioned, repeatable migration compatible with that database engine. Preserve current catalog and business records.
5. Upload changed application files and assets. Keep `annam-private` outside `public_html`. Do not replace the site's database, installation settings, credentials or media with files from a starter ZIP. Do not run a fresh-store initializer on the existing site.
6. Update the asset version/cache key and clear relevant hosting/CDN/browser caches, then verify the installed site using the acceptance checks above.
7. Return the changed-file list, test results, migration instructions if any, and an updated password-free ZIP for future installations. Include no production credentials or private setup keys in that ZIP.

Completion means both the saved category order and the visible customer order remain consistent after reload, and the red stock badge is readable on desktop and mobile.

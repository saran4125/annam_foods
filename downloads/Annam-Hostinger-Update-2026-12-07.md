# Annam Foods — Hostinger PHP update handoff

Date: 7 December 2026
Recipient: Developer maintaining the PHP test site already hosted on Hostinger

This document is for updating the Hostinger installation. The Python and PHP source branches have been updated separately; publishing those branches does not update Hostinger automatically.

## Source to use

- Repository: https://github.com/saran4125/annam_foods
- PHP branch: `php-rebuild`
- PHP change commit: `b96ac8e6bb3bd7eb8bd5182aac55780ebd23c9b2`
- Previous supplied PHP ZIP source: `f3160a4bfc72eb56c25c0197d04100d582fa73bc`
- Review the exact changes: https://github.com/saran4125/annam_foods/compare/f3160a4bfc72eb56c25c0197d04100d582fa73bc...b96ac8e6bb3bd7eb8bd5182aac55780ebd23c9b2

Use the PHP code from that commit. Review and merge any Hostinger-specific edits before replacing files. No database schema migration is required for this update: the code uses the existing category `parent_id` and product `display_positions` fields from the supplied ZIP.

## 1. Independent product order inside each category

### Problem fixed

Vathal & Vadagams and other custom categories were using the shared Shop positions, and custom-category listings could read a different ordering field from the edit form. Moving another shop product could change the category's apparent order.

### New behaviour

- Open Categories, select a category, edit a product, and set Display order to a positive position such as 2.
- The product is inserted at that position within that category. Other products in the category shift accordingly.
- Reopening the category or edit form uses the same saved category position.
- Positions are independent between custom categories, Breakfast, Lunch, Dinner and the overall Shop list.
- A product assigned to multiple custom categories can have a different position in each.
- Category default sorting uses the saved position before pagination. Explicit customer price/name sorts still work.
- Saving unrelated product fields with an unchanged position does not move the product. Hidden/out-of-stock members retain their place in the saved category sequence.

Implementation: custom positions use keys such as `category:123` in the existing `display_positions` map. Moves preserve other category keys and the existing meal/Shop positions. Existing unpositioned categories use a deterministic fallback; they do not require destructive data conversion. Moves made through the product-save service are transactional and use the existing store lock.

## 2. Clear Out of stock badge

The public badge now uses:

| Property | Value |
| --- | --- |
| Text | Out of stock |
| Text colour | Dark red `#B91C1C` |
| Background | Light red `#FEE2E2` |
| Border | `1px solid #FCA5A5` |
| Font | Bold, weight 700, 14px |
| Padding | 6px vertically, 12px horizontally |

This is a presentation change for stock badges on product/meal cards and product details. It does not change inventory values or enable purchasing unavailable products. Other closed-meal status labels retain their own styling.

## 3. Subcategories that also remain visible separately

### Customer behaviour

Existing categories can appear inside another category as subcategories without duplicating the categories or products.

Example: choose an existing category as a subcategory of Pakshanams. When the customer opens Pakshanams:

1. Its subcategory links appear above the products.
2. The product list includes eligible products directly in Pakshanams and in its active descendant categories.
3. A product appearing through more than one membership is listed once.
4. Clicking the subcategory opens its original category URL and its products.
5. That subcategory also stays visible independently in the main category section, provided it is visible and contains eligible shop products.

A category without subcategories retains its normal product listing. Subcategory cards reflow into a vertical grid on small screens. Pantry product totals count unique products instead of summing overlapping parent/child shelf totals.

### Admin workflow

1. Open Categories and edit the category that should contain subcategories.
2. Under **Related categories**, click **Select existing categories** and search in the picker.
3. Tick the desired categories, click **Done**, then save the category.
4. Reopen the form to confirm the selections are saved.

The existing category tree has **one nesting parent per category**. Selecting a category under a different parent moves its nesting link; it does not move its products or remove its standalone category page. Deselecting a child removes the nesting link without deleting the category or its products. Subcategory cards follow the existing category Display order.

Server-side validation rejects self-links, circular nesting and categories from another store. Existing visibility, stock, delivery and Order separately rules continue to apply. Nesting a category does not bypass checkout restrictions.

## 4. Clearer shop category navigation — latest visual update

- **Keep the horizontal category filter strip on the main `/shop/` page**, including main-Shop search/pagination. **Hide it only on individual `/shop/<category>/` pages.** This is determined by whether a category is selected, regardless of how the customer opens the page. The homepage category section remains available.
- Replace the small subcategory pills with a section headed **Related items**, followed by **Explore more from our kitchen.**
- Each subcategory is a larger clickable card, with an 80px image (or styled initial when no image exists), a bold category name and **View products →**.
- Cards use a light orange background `#FFF1DF`, orange border `#F4B26A`, rounded corners and a visible keyboard focus outline. The layout uses multiple columns on desktop and reflows on mobile without a horizontal page scroll.
- Category pages include a **← Shop all products** link. Search, product count, sorting and the products stay below the subcategory cards.
- No catalog relationships or products are changed by this visual update.

If the earlier 7 December category/stock update is already installed, this visual follow-up changes only:

1. `php-app/views/shop.php` → `annam-private/views/shop.php`
2. `php-app/public/assets/storefront.css` → `public_html/assets/storefront.css`

Review just the visual follow-up here: https://github.com/saran4125/annam_foods/compare/75bb9c65cc17260192395e8ebd86980ca82363f0...b96ac8e6bb3bd7eb8bd5182aac55780ebd23c9b2

The earlier filter-only correction changed only the Shop template. For the latest selector changes, upload all four files listed in section 5 below.

After uploading, clear relevant caches. Verify the filter strip is visible on the main Shop page, clicking a filter opens the selected category without that strip, the larger subcategory cards remain above products, every card opens the correct category, and 360px/390px layouts have no overflow. Confirm ordinary search, price/name sorting and pagination still work.

## 5. Simpler existing-category selector and Related items heading

The website displays **Related items** instead of Browse subcategories. Existing category links and their products keep the same behaviour.

The admin edit form no longer displays a long list of switches. It shows:

- A **Select existing categories** button.
- A selected-category count and removable name chips.
- A searchable popup with ordinary checkboxes in a compact grid.
- **Done** to return to the edit form; **Save category** applies the selection to the database.

New-category forms start with no categories selected; existing-category forms recall their saved selections. Search preserves all selections. Reopening the popup preserves changes made in the form. Removing a chip unticks its category. Escape/Close closes the popup without saving the main form. The existing server-side validation, store scoping, saved category links and main-Shop-only filter rule remain unchanged. No schema or data migration is required.

If all earlier changes in this document are already installed, upload these four files for the latest selector/heading update:

| Repository file | Hostinger destination |
| --- | --- |
| `php-app/views/resource-edit.php` | `annam-private/views/resource-edit.php` |
| `php-app/views/shop.php` | `annam-private/views/shop.php` |
| `php-app/public/assets/related-category-picker.css` **(new)** | `public_html/assets/related-category-picker.css` |
| `php-app/public/assets/related-category-picker.js` **(new)** | `public_html/assets/related-category-picker.js` |

Both new assets are required. Without JavaScript, the checkbox list remains available as a fallback. With JavaScript enabled, the closed picker leaves a compact selection summary on the form. No fresh-store setup or database replacement is needed.

Verify search, selection, Done/reopen, chip removal, no-match feedback, keyboard closing, and saving/reopening the real category form. Check popup layout at 360px, 390px and desktop widths. Confirm closed-popup selections are included in the saved form and the website heading reads Related items.

## 6. Remove the master Shop tile from the homepage carousel

The Shop category represents every shop product, so it should not appear as an individual tile beside Podi, Sweets, Pickles and other real shelves.

- Skip the category whose slug is `shop` when rendering the homepage category carousel.
- Preserve all other eligible category tiles and the **Shop all** link.
- Keep the master category in the database and admin. Do not delete it, change its visibility setting, move its products or alter order history.
- Keep the main `/shop/` page and its category filter available. The earlier rule hiding that filter on individual category pages remains unchanged.

For this latest change alone, update `php-app/views/home.php` → `annam-private/views/home.php`. No new assets or migration are needed. Confirm that the Shop circle is absent from the homepage carousel, other category tiles still open their products, and Shop all opens the complete catalog.

## Files to update on Hostinger

Source directory mapping in the supplied hosting package:

| Repository file | Hostinger destination |
| --- | --- |
| `php-app/src/CategoryTree.php` **(new)** | `annam-private/src/CategoryTree.php` |
| `php-app/src/DisplayOrder.php` | `annam-private/src/DisplayOrder.php` |
| `php-app/src/Resources.php` | `annam-private/src/Resources.php` |
| `php-app/src/ParityRoutes.php` | `annam-private/src/ParityRoutes.php` |
| `php-app/src/PublicCatalog.php` | `annam-private/src/PublicCatalog.php` |
| `php-app/src/Store.php` | `annam-private/src/Store.php` |
| `php-app/views/resource-edit.php` | `annam-private/views/resource-edit.php` |
| `php-app/views/shop.php` | `annam-private/views/shop.php` |
| `php-app/views/home.php` | `annam-private/views/home.php` |
| `php-app/public/assets/storefront.css` | `public_html/assets/storefront.css` |
| `php-app/public/assets/owner.css` | `public_html/assets/owner.css` |
| `php-app/public/assets/related-category-picker.css` **(new)** | `public_html/assets/related-category-picker.css` |
| `php-app/public/assets/related-category-picker.js` **(new)** | `public_html/assets/related-category-picker.js` |

`php-app/tests/run.php` also has updated regression coverage; use it in a disposable test database, not against the hosted site's business database. The new CategoryTree class is loaded by the existing autoloader; no extra Composer package is required.

## Safe update steps

1. Back up the current database, private settings and uploaded media. Keep a copy of the files being replaced for rollback.
2. Compare the installed code with the PHP commit above. Merge any changes your team has already made on Hostinger.
3. Upload the listed application files together, including the new `CategoryTree.php`, and the two CSS files.
4. Keep `annam-private` outside `public_html`. Preserve `storage`, the current database, `installation.json`, `.env`, setup keys and media. Do not replace them with starter files or run `--new-store`.
5. Clear any relevant Hostinger/CDN cache and refresh the browser. Existing asset-version helpers change the CSS URLs when these files change. If PHP opcode caching retains old code, refresh it through the hosting controls.
6. Run the acceptance checks below on the Hostinger test site before using the changes on a production store.

## Acceptance checks

- Vathal & Vadagams: move a product to 2, save, reload, and reopen its edit form; it remains at 2.
- Reorder a Podi product and an overall Shop product; the saved Vathal & Vadagams order remains unchanged.
- Move a product shared between two categories in only one category; verify the other category's sequence remains unchanged.
- Check first, middle and last positions, multi-page categories and customer price/name sorting.
- Edit only a product name/price or stock flag; confirm its existing category position remains stable.
- Select two existing subcategories under a parent; reopen admin and verify the saved selections and search.
- Open the parent publicly; subcategory links appear above direct plus descendant products, without duplicates.
- Open each subcategory independently and verify it still appears in the main category section when eligible.
- Remove a subcategory association; the category, products and standalone URL remain intact.
- Reject self-links, a cycle such as A → B → A, and a category from another store.
- Check the bold red Out of stock badge on meal cards, shop cards and product details. Unavailable products must remain unpurchasable.
- Check desktop, 390px and 360px mobile widths: no page overflow, clipped labels or overlapping price/badge.
- Confirm existing orders, invoices, customer details, delivery fees and Order separately restrictions are unchanged.

## Verification of the source changes

- Python source: full PostgreSQL suite passed, 777 tests.
- PHP branch: full PostgreSQL project suite passed, 546 tests.
- Native PHP behavioural suite passed on PostgreSQL and SQLite, 118 tests on each backend, including new category ordering/nesting checks. Fixture records were rolled back.

These source checks do not certify your Hostinger installation until the updated files are uploaded and the site-specific acceptance checks pass.

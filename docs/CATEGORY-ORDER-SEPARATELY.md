# Orders restricted to one category

In **Manage → Categories**, turn on **Order separately** for a category, or
change the same switch in its edit form. Create dishes and shop products normally
and assign them to that category first.

When enabled, an order containing any of its products can contain only products
from that category. Multiple products from the category can share an order.
Products outside it remain available for a separate order. Subcategories are
included; a subcategory with its own switch enabled imposes its narrower rule.
The four default categories use their existing admin library membership.

The switch defaults to OFF. Turning it off restores the normal combination
rules. Visibility and stock switches remain independent. Saved orders and invoice
snapshots are not changed.

Website adds, final checkout pricing and manual bookings enforce the rule on the
server. Manual booking also explains the restriction immediately in its summary.
A cart built before the setting changed is checked again at checkout. Remove the
outside products, or place them in a separate order. Existing date, meal,
delivery-area and stock rules still apply: shop products can accompany any meal,
and Dinner remains separate from Breakfast/Lunch.

Python applies migration `catalog.0011_category_order_separately` on deployment.
Native PHP adds the default-OFF column through its normal additive schema update.
For a manual PHP installation, run `php bin/prepare-copy.php --confirm-test-copy`
from the PHP application directory before serving the updated code. This command
updates the existing database schema; do not replace the database with a fresh
sample. Render runs it during normal startup.

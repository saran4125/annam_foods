# PHP invoice update — no ZIP password

The delivery/collection date is larger and bold in print and PDF. The shipping address shows the entered address lines and pincode once, without appending delivery-zone, city, state or country metadata. Existing stored addresses and invoices remain unchanged; this updates presentation.

Source revision a3bd83d7abd566e169e54a1355b93ae5352a51f7. Clean meal URLs and prior PHP changes are included.

The ZIP is not encrypted. No installation keys or setup token are included in this public download. For a fresh install, follow READ-ME-FIRST.txt and run `php bin/init-local.php --new-store` from the private folder on your hosting account. For updates, preserve your existing database/private configuration and do not run fresh initialization against existing orders.

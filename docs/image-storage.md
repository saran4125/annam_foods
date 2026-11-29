# Website image files

All uploaded food, category, banner and branding images use the media folder
configured by `PUBLIC_MEDIA_ROOT` (Django's `MEDIA_ROOT`). The database keeps
file paths and metadata. Existing editor images additionally keep a recovery
copy in the database and materialize a real file in `media/website/`.

| Folder | Content |
| --- | --- |
| menu/ | Dish and shop photos |
| categories/ | Category artwork |
| banners/ | Offer banners |
| brand/ | Website and bill logos |
| campaigns/ | Campaign artwork |
| imported/ | Configured images copied from static files or approved HTTPS sources |
| website/ | Legacy editor photos, served through the access-controlled image endpoint |

When serving media through a reverse proxy or bucket, block direct access to
`/media/website/*`. The included Caddy example does this; Django also rejects
these public paths. Use the existing `/platform/assets/...` endpoint so draft
and tenant access checks still run.

Run `python manage.py materialize_media --tenant annam --download` to copy
bundled images, materialize legacy editor images, and replace configured image
links with media paths after successful downloads. Startup runs the local
recovery before serving and imports remaining external configuration images
after the catalog seed/restore. Only the known Annam source hosts are permitted;
redirects, non-image payloads and oversized images are rejected. Failed imports
are reported and retain the original URL rather than replacing it with a
missing file. This command does not fetch CSS, fonts, payment scripts or normal
links. These are not image assets.

Existing owner replacements always take precedence over bundled recovery
files. Issued invoice data is not rewritten; the known historical static logo
path is resolved to the equivalent media logo during rendering.

Use Render's persistent disk configuration (`render.paid.yaml`) for permanent
uploads. The free configuration's `/tmp/media` folder is temporary. Imported
catalog and bundled files can be restored, but arbitrary newly uploaded dish,
category and banner photos require persistent storage and backups.

## Public upload recovery (29 November 2026)

The default public storage is RecoverableImageStorage. Staff image uploads use
immutable, tenant-specific paths and retain their bytes in PublicImageBackup.
When a temporary media file is lost, the public media endpoint restores only the
current tenant's matching backup. A file already on disk takes precedence.
Custom PUBLIC_MEDIA_BACKEND settings retain their configured behavior. Private
bills and draft website images keep their separate storage/access rules.

This protects new uploads; it cannot reconstruct files lost before backups were
created. Poori.jpg and Ildy_web.jpg have bundled catalogue-original recovery.
Vadacurry_Web.jpg and Rava_Uppuma_Web.jpg returned 404 on the Python and PHP sites
and were absent from the available workspace copies. Their original uploads need
to be provided again; they are not substituted with unrelated food photos.

For existing staff replacements lost before this change, the public endpoint
can also restore that same product's checksum-verified original catalogue image,
using its saved retailer/source ID and the matching tenant manifest. It does not
guess photos from similar names and never overwrites a file that still exists.
A lost custom replacement may therefore revert to its original catalogue photo.
Items without a saved catalogue original still require their original upload.

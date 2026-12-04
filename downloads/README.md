# PHP hosting package with clean meal URLs

Source revision f7cc7e8. Fresh PHP 8.2+ / SQLite installation.

Customer examples: /menu/today/breakfast/ and /menu/tomorrow/dinner/.
Staff examples: /manage/dishes/today/breakfast/, /manage/dishes/tomorrow/dinner/ and /manage/dishes/shop/.
Legacy meal/date links redirect to readable addresses. Search and stock/status filters are preserved.

AES-256 protected ZIP; extraction password supplied privately to the owner. Use Keka on macOS or 7-Zip on Windows. Read READ-ME-FIRST.txt after extraction. Keep annam-private outside public_html. The starter database excludes existing Render orders and customer history; do not overwrite an existing installation database or private configuration with the fresh seed.

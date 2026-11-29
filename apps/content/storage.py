"""Materialize recoverable image sources as files in MEDIA_ROOT.

Legacy editor bytes remain a recovery copy. Draft image files are served only
through the existing authenticated image endpoint, never the public media view.
"""
from django.conf import settings
from django.core.files.base import ContentFile
from django.core.files.storage import FileSystemStorage

LEGACY_BILL_LOGO = '/static/branding/annam-bill-logo.png'
BILL_LOGO = '/media/brand/annam-bill-logo.png'


def media_storage():
    return FileSystemStorage(location=settings.MEDIA_ROOT, base_url='/media/')


def write_missing(name, data):
    storage = media_storage()
    if not storage.exists(name):
        saved = storage.save(name, ContentFile(data))
        # Another worker may have written the same deterministic file first.
        if saved != name:
            storage.delete(saved)
    return name


def editor_image_file(image):
    extension = {'image/jpeg': '.jpg', 'image/png': '.png', 'image/webp': '.webp'}[image.content_type]
    name = f'website/{image.tenant_id}/{image.pk}{extension}'
    write_missing(name, bytes(image.data))
    return media_storage().open(name, 'rb')


def restore_bundled_media():
    from django.contrib.staticfiles import finders
    restored = 0
    for finder in finders.get_finders():
        for name, storage in finder.list([]):
            if name.startswith('public-media/') and name.lower().endswith(
                    ('.jpg', '.jpeg', '.png', '.webp', '.gif', '.svg', '.avif')):
                relative = name.removeprefix('public-media/')
                if not media_storage().exists(relative):
                    with storage.open(name, 'rb') as source:
                        write_missing(relative, source.read())
                    restored += 1
    return restored


class RecoverableImageStorage(FileSystemStorage):
    """Public image files remain file-backed, with a tenant-scoped recovery copy."""
    def _save(self, name, content):
        from pathlib import PurePosixPath
        from uuid import uuid4
        from apps.tenancy.context import get_current_tenant
        from .models import PublicImageBackup
        tenant=get_current_tenant()
        path=PurePosixPath(name)
        if tenant is None or path.parts[0]=='website' or path.suffix.lower() not in {'.jpg','.jpeg','.png','.webp','.gif','.avif','.ico'}:
            return super()._save(name,content)
        # A fresh immutable path avoids accidentally reusing another upload's URL.
        name=f'{path.parts[0]}/{tenant.pk}/{uuid4().hex}{path.suffix.lower()}'
        content.seek(0)
        data=content.read(10*1024*1024+1)
        if len(data)>10*1024*1024:
            from django.core.exceptions import ValidationError
            raise ValidationError('Image must be no larger than 10 MB.')
        content.seek(0)
        saved=super()._save(name,content)
        try:
            PublicImageBackup.objects.create(name=saved,data=data)
        except Exception:
            self.delete(saved)
            raise
        return saved


def preserve_catalog_photos(tenant):
    """Back up referenced public files that predate recoverable uploads."""
    from apps.tenancy.context import tenant_context
    from apps.catalog.models import MenuItem, MenuCategory
    from .models import Banner, PublicImageBackup
    from .public_media import recover_catalog_image
    from PIL import Image
    from io import BytesIO
    missing=[]
    saved=0
    with tenant_context(tenant):
        for model in (MenuItem, MenuCategory, Banner):
            for row in model.objects.exclude(image='').iterator():
                name=row.image.name
                if name.startswith(('http:', 'https:')):continue
                backup=PublicImageBackup.objects.filter(name=name).first()
                if backup:
                    write_missing(name,bytes(backup.data))
                    continue
                if not media_storage().exists(name) and model is MenuItem:
                    recover_catalog_image(name)
                if not media_storage().exists(name):
                    missing.append({'id':row.pk,'model':model._meta.label,'name':str(row),'image':name})
                    continue
                with media_storage().open(name,'rb') as image:data=image.read(10*1024*1024+1)
                if len(data)>10*1024*1024:continue
                try:Image.open(BytesIO(data)).verify()
                except Exception:continue
                _,created=PublicImageBackup.objects.get_or_create(name=name,defaults={'data':data})
                saved+=int(created)
    return {'backed_up':saved,'missing':missing}

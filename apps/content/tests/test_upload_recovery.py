from io import BytesIO
import pytest
from PIL import Image
from django.core.files.base import ContentFile
from apps.content.models import PublicImageBackup
from apps.content.storage import RecoverableImageStorage
from apps.tenancy.context import tenant_context
from apps.tenancy.models import Tenant,TenantDomain

@pytest.mark.django_db
def test_staff_upload_recovers_after_media_disk_loss_without_crossing_tenants(client,settings,tmp_path):
    settings.MEDIA_ROOT=tmp_path;settings.SERVE_MEDIA=True
    a=Tenant.objects.create(slug='upload-a',name='A');b=Tenant.objects.create(slug='upload-b',name='B')
    TenantDomain.objects.create(tenant=a,hostname='upload-a.localhost');TenantDomain.objects.create(tenant=b,hostname='upload-b.localhost')
    data=BytesIO();Image.new('RGB',(20,20),'orange').save(data,format='PNG');raw=data.getvalue()
    storage=RecoverableImageStorage(location=tmp_path,base_url='/media/')
    with tenant_context(a):
        name=storage.save('menu/owner.png',ContentFile(raw))
        assert bytes(PublicImageBackup.objects.get(name=name).data)==raw
    storage.delete(name)
    assert client.get('/media/'+name,HTTP_HOST='upload-b.localhost').status_code==404
    r=client.get('/media/'+name,HTTP_HOST='upload-a.localhost');assert r.status_code==200
    assert b''.join(r.streaming_content)==raw and storage.exists(name)
    (tmp_path/name).write_bytes(b'current owner replacement')
    r=client.get('/media/'+name,HTTP_HOST='upload-a.localhost');assert b''.join(r.streaming_content)==b'current owner replacement'

@pytest.mark.django_db
@pytest.mark.parametrize('path',['menu/Poori.jpg','menu/Ildy_web.jpg'])
def test_missing_named_breakfast_photos_have_bundled_catalog_recovery(client,settings,tmp_path,path):
    settings.MEDIA_ROOT=tmp_path;settings.SERVE_MEDIA=True
    t=Tenant.objects.create(slug='named-photo',name='Named photo');TenantDomain.objects.create(tenant=t,hostname='named-photo.localhost')
    r=client.get('/media/'+path,HTTP_HOST='named-photo.localhost');assert r.status_code==200
    Image.open(BytesIO(b''.join(r.streaming_content))).verify()

@pytest.mark.django_db
def test_lost_staff_replacement_uses_only_that_items_verified_catalog_original(client,settings,tmp_path):
    from apps.catalog.models import MenuItem
    settings.MEDIA_ROOT=tmp_path;settings.SERVE_MEDIA=True
    t=Tenant.objects.create(slug='annam',name='Recovery');TenantDomain.objects.create(tenant=t,hostname='catalog-recover.localhost')
    with tenant_context(t):MenuItem.objects.create(name='Renamed breakfast',price=100,retailer_id='SI1',image='menu/lost-owner-idly.jpg')
    r=client.get('/media/menu/lost-owner-idly.jpg',HTTP_HOST='catalog-recover.localhost');assert r.status_code==200
    Image.open(BytesIO(b''.join(r.streaming_content))).verify()


@pytest.mark.django_db
def test_existing_staff_photos_are_preserved_before_a_later_disk_loss(client,settings,tmp_path):
    from apps.catalog.models import MenuItem
    from apps.content.storage import preserve_catalog_photos
    settings.MEDIA_ROOT=tmp_path;settings.SERVE_MEDIA=True
    tenant=Tenant.objects.create(slug='preserve-old',name='Preserve')
    TenantDomain.objects.create(tenant=tenant,hostname='preserve-old.localhost')
    data=BytesIO();Image.new('RGB',(10,10),'green').save(data,format='PNG');raw=data.getvalue()
    path=tmp_path/'menu'/'old-upload.png';path.parent.mkdir();path.write_bytes(raw)
    with tenant_context(tenant):MenuItem.objects.create(name='Vadacurry',price=80,image='menu/old-upload.png')
    assert preserve_catalog_photos(tenant)=={'backed_up':1,'missing':[]}
    path.unlink()
    r=client.get('/media/menu/old-upload.png',HTTP_HOST='preserve-old.localhost')
    assert r.status_code==200 and b''.join(r.streaming_content)==raw

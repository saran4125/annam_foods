from decimal import Decimal
from django.urls import reverse
from apps.delivery.models import DeliveryZone
from apps.delivery.services import zones_for_pincode
from apps.tenancy.context import tenant_context
from .test_owner import kitchens, owner, signed_in


def payload(names=('Area A','Area B')):
    data={'pincode':'600005','areas-TOTAL_FORMS':str(len(names)), 'areas-INITIAL_FORMS':'0','areas-MIN_NUM_FORMS':'1','areas-MAX_NUM_FORMS':'100'}
    for i,name in enumerate(names):
        data.update({f'areas-{i}-area_name':name,f'areas-{i}-delivery_fee':str(10+i*10),f'areas-{i}-min_order':'0',f'areas-{i}-active':'on'})
    return data


def test_one_pincode_saves_multiple_area_prices_and_edits_them_together(signed_in,kitchens):
    url=reverse('owner:new',args=['zones'])
    assert signed_in.get(url,HTTP_HOST='annam.localhost').status_code==200
    response=signed_in.post(url,payload(),HTTP_HOST='annam.localhost')
    assert response.status_code==302
    with tenant_context(kitchens[0]):
        rows=list(zones_for_pincode('600005'))
        assert [z.delivery_fee for z in rows]==[Decimal('10'),Decimal('20')]
    data=payload(('Area A','Area B','Area C'));data['areas-INITIAL_FORMS']='2'
    for i,row in enumerate(rows):data[f'areas-{i}-id']=str(row.pk)
    data['areas-0-delivery_fee']='35'
    response=signed_in.post(reverse('owner:edit',args=['zones',rows[0].pk]),data,HTTP_HOST='annam.localhost')
    assert response.status_code==302
    with tenant_context(kitchens[0]):
        assert DeliveryZone.objects.get(pk=rows[0].pk).delivery_fee==Decimal('35')
        assert len(zones_for_pincode('600005'))==3


def test_invalid_group_saves_no_partial_areas(signed_in,kitchens):
    data=payload(('Area A',' area a '))
    response=signed_in.post(reverse('owner:new',args=['zones']),data,HTTP_HOST='annam.localhost')
    assert response.status_code==200
    assert b'Use a different name' in response.content
    with tenant_context(kitchens[0]):assert not DeliveryZone.objects.exists()
    data=payload();data['areas-1-delivery_fee']='-10'
    response=signed_in.post(reverse('owner:new',args=['zones']),data,HTTP_HOST='annam.localhost')
    assert response.status_code==200
    with tenant_context(kitchens[0]):assert not DeliveryZone.objects.exists()


def test_group_cannot_edit_another_tenants_area(signed_in,kitchens):
    with tenant_context(kitchens[1]):
        other=DeliveryZone.objects.create(pincode='600005',area_name='Other area',delivery_fee=90)
    data=payload(('Area A',));data['areas-0-id']=str(other.pk);data['areas-INITIAL_FORMS']='1'
    response=signed_in.post(reverse('owner:new',args=['zones']),data,HTTP_HOST='annam.localhost')
    assert response.status_code==200
    with tenant_context(kitchens[0]):assert not DeliveryZone.objects.exists()
    other.refresh_from_db();assert other.delivery_fee==90


def test_group_rejects_existing_duplicate_and_keeps_submitted_rows(signed_in,kitchens):
    with tenant_context(kitchens[0]):DeliveryZone.objects.create(pincode='600005',area_name='Area B')
    response=signed_in.post(reverse('owner:new',args=['zones']),payload(),HTTP_HOST='annam.localhost')
    assert response.status_code==200
    assert b'already exists' in response.content
    assert b'Area A' in response.content
    with tenant_context(kitchens[0]):assert DeliveryZone.objects.count()==1

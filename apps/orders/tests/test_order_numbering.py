from django.utils import timezone
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from unittest.mock import patch

import pytest
from django.db import close_old_connections, connections
from apps.orders.models import Order, OrderSequence
from apps.orders.services import generate_order_number
from apps.orders.tests.test_orders import kitchen, shop, place
from apps.billing.services import create_staff_order
from apps.tenancy.context import tenant_context
from apps.tenancy.models import Tenant
from apps.catalog.models import MenuItem


def staff(tenant, item, token, channel='manual'):
    return create_staff_order(tenant, name='Number buyer', phone='919123456789', channel=channel,
        payment_mode='cod', requested=[(item.pk, 1, 'snacks' if item.fulfilment == 'courier' else 'lunch')],
        token=token, actor='test', fulfilment_method='collection', delivery_date=timezone.localdate())


def test_website_manual_and_whatsapp_share_continuous_numbers_and_retries_keep_reference(kitchen, shop):
    with tenant_context(kitchen):
        first = place(kitchen, shop, external_ref='number-first')
        second = staff(kitchen, shop['meals'], 'number-second')
        third = staff(kitchen, shop['meals'], 'number-third', 'whatsapp')
        assert [o.order_no for o in [first, second, third]] == ['ANNAM-00001', 'ANNAM-00002', 'ANNAM-00003']
        assert staff(kitchen, shop['meals'], 'number-second').pk == second.pk
        assert place(kitchen, shop, external_ref='number-first').pk == first.pk
        assert OrderSequence.objects.get().next_no == 4
        # Date arguments remain compatible but no longer reset or alter the sequence.
        assert generate_order_number(kitchen, date(2030, 4, 1)) == 'ANNAM-00004'
        assert generate_order_number(kitchen, date(2031, 1, 1)) == 'ANNAM-00005'


def test_upgrade_continues_after_legacy_orders_without_changing_any_existing_reference(kitchen, shop):
    with tenant_context(kitchen):
        legacy = place(kitchen, shop)
        Order.objects.filter(pk=legacy.pk).update(order_no='ANNAM-20261202-2700')
        OrderSequence.objects.all().delete()  # model the first deploy onto a legacy database
        new = staff(kitchen, shop['meals'], 'after-legacy')
        assert new.order_no == 'ANNAM-00002'
        legacy.refresh_from_db(); assert legacy.order_no == 'ANNAM-20261202-2700'
        # Imports with a higher sequential reference must never be reused either.
        Order.objects.filter(pk=new.pk).update(order_no='ANNAM-00100')
        OrderSequence.objects.all().delete()
        assert staff(kitchen, shop['meals'], 'after-import').order_no == 'ANNAM-00101'
        Order.objects.filter(pk=new.pk).delete()
        assert staff(kitchen, shop['meals'], 'after-delete').order_no == 'ANNAM-00102'


def test_failed_orders_roll_back_the_number_and_stores_have_independent_counters(kitchen, shop):
    with tenant_context(kitchen):
        with patch('apps.catalog.inventory.reserve', side_effect=ValueError('Unavailable now')):
            with pytest.raises(ValueError, match='Unavailable now'):
                staff(kitchen, shop['meals'], 'failed-number')
        assert not OrderSequence.objects.exists() and not Order.objects.exists()
        assert staff(kitchen, shop['meals'], 'works-number').order_no == 'ANNAM-00001'
    other = Tenant.objects.create(slug='other', name='Other')
    with tenant_context(other):
        assert generate_order_number(other) == 'OTHER-00001'
        with pytest.raises(ValueError, match='current store'):
            generate_order_number(kitchen)
    with tenant_context(kitchen): assert OrderSequence.objects.get().next_no == 2


@pytest.mark.django_db(transaction=True)
def test_concurrent_staff_bookings_receive_unique_consecutive_numbers():
    tenant = Tenant.objects.create(slug='concurrent', name='Concurrent store')
    with tenant_context(tenant): item = MenuItem.objects.create(name='Shop mix', price=100, fulfilment='courier')
    def book(index):
        close_old_connections()
        try:
            with tenant_context(tenant): return staff(tenant, item, f'parallel-{index}').order_no
        finally:
            connections.close_all()
    with ThreadPoolExecutor(max_workers=4) as pool: numbers = list(pool.map(book, range(4)))
    assert sorted(numbers) == [f'CONCURRENT-{i:05d}' for i in range(1, 5)]
    with tenant_context(tenant): assert OrderSequence.objects.get().next_no == 5

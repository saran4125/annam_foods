"""Continuous order references; existing references are never rewritten."""
import re
from django.db import transaction
from apps.tenancy.context import get_current_tenant
from apps.tenancy.models import Tenant
from .models import Order, OrderSequence


@transaction.atomic
def allocate_order_number(tenant):
    """Allocate inside order creation, so a failed order rolls its number back."""
    if get_current_tenant().pk != tenant.pk:
        raise ValueError('Use the current store to allocate an order number.')
    Tenant.objects.select_for_update().get(pk=tenant.pk)
    prefix = tenant.slug.upper()[:10]
    counter = OrderSequence.objects.select_for_update().first()
    if counter is None:
        # Continue after existing orders when upgrading a store with legacy references.
        start = Order.objects.count() + 1
        pattern = re.compile(re.escape(prefix) + r'-(\d+)$')
        for reference in Order.objects.filter(order_no__startswith=prefix + '-').values_list('order_no', flat=True).iterator():
            match = pattern.fullmatch(reference)
            if match:
                start = max(start, int(match.group(1)) + 1)
        counter = OrderSequence.objects.create(next_no=start)
    value = max(1, counter.next_no)
    while Order.objects.filter(order_no=f'{prefix}-{value:05d}').exists():
        value += 1
    counter.next_no = value + 1
    counter.save(update_fields=['next_no'])
    return f'{prefix}-{value:05d}'

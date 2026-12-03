"""Invoice-linked references keep the original order identity searchable."""
import re
from django.db.models import Q
from apps.tenancy.context import get_current_tenant
from .models import Order


def assign_invoice_reference(order, financial_year, sequence):
    if get_current_tenant().pk != order.tenant_id:
        raise ValueError('Use the current store to link an invoice reference.')
    prefix = order.tenant.slug.upper()[:10]
    reference = f'{prefix}-{sequence:05d}'
    if Order.objects.filter(invoice_order_no=reference).exclude(pk=order.pk).exists():
        reference = f'{prefix}-{financial_year}-{sequence:05d}'
    Order.objects.filter(pk=order.pk).update(invoice_order_no=reference)
    order.invoice_order_no = reference
    return reference


def reference_query(query):
    result = Q(order_no__icontains=query) | Q(invoice_order_no__icontains=query)
    tenant = get_current_tenant()
    match = re.fullmatch(re.escape(tenant.slug.upper()[:10]) + r'-P(\d+)', query.upper())
    if match:
        result |= Q(pk=int(match.group(1)))
    return result

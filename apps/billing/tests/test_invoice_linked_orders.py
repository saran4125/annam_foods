from copy import deepcopy
from importlib import import_module
from io import BytesIO

import pytest
from django.apps import apps
from django.db import connection
from pypdf import PdfReader
from apps.billing.models import Invoice
from apps.billing.pdf import invoice_pdf
from apps.billing.presentation import receipt_details
from apps.billing.services import issue_bill, issue_credit_note, save_billing_settings
from apps.billing.tests.test_services import billing_order
from apps.orders.models import Order
from apps.orders.references import assign_invoice_reference, reference_query
from apps.tenancy.context import tenant_context, all_tenants
from apps.tenancy.models import Tenant, BillingProfile


def test_invoice_sequence_sets_the_public_order_number_without_changing_the_original_booking(billing_order):
    tenant, order = billing_order
    with tenant_context(tenant):
        original = order.order_no; pending = order.display_order_no
        save_billing_settings(BillingProfile.objects.get(tenant=tenant), next_number=53)
        invoice = issue_bill(order); order.refresh_from_db()
        expected = tenant.slug.upper()[:10] + '-00053'
        assert order.display_order_no == expected and order.order_no == original
        assert invoice.buyer['order_no'] == expected and invoice.order_reference == expected
        assert receipt_details(invoice)['order_reference'] == expected
        assert expected in PdfReader(BytesIO(invoice_pdf(invoice))).pages[0].extract_text()
        assert issue_bill(order).pk == invoice.pk
        for query in [expected, original, pending]:
            assert list(Order.objects.filter(reference_query(query))) == [order]
        credit = issue_credit_note(invoice, 5)
        assert credit.order_reference == expected


def test_existing_invoice_backfill_preserves_issued_snapshots_and_qualifies_repeated_year_sequences(billing_order):
    tenant, order = billing_order
    with tenant_context(tenant):
        first = issue_bill(order)
        old_buyer = {**first.buyer, 'order_no': 'ANNAM-20261202-6101'}
        # Represent invoices imported from the previous application version.
        Invoice.objects.filter(pk=first.pk).update(buyer=old_buyer)
        Order.objects.filter(pk=order.pk).update(invoice_order_no='')
        order.pk = None; order.order_no = 'ANNAM-20261202-5777'; order.invoice_order_no=''; order.save()
        fields = {f.name: getattr(first, f.name) for f in first._meta.fields if f.name not in ['id','order','original']}
        second = Invoice.objects.create(**{**fields, 'financial_year':'27-28','number':'AF/27-28/00001','sequence_no':1,'order':order})
        before = deepcopy(list(Invoice.objects.order_by('pk').values('number','buyer','seller','lines','total','payment_ref')))
    migration = import_module('apps.orders.migrations.0010_invoice_linked_order_reference')
    with all_tenants(): migration.link_existing(apps, connection.schema_editor())
    with tenant_context(tenant):
        linked = list(Order.objects.order_by('pk'))
        prefix = tenant.slug.upper()[:10]
        assert [o.display_order_no for o in linked] == [prefix+'-00001', prefix+'-27-28-00001']
        assert list(Invoice.objects.order_by('pk').values('number','buyer','seller','lines','total','payment_ref')) == before
        first.refresh_from_db()
        assert receipt_details(first)['order_reference'] == prefix+'-00001'
        assert prefix+'-00001' in PdfReader(BytesIO(invoice_pdf(first))).pages[0].extract_text()
    other = Tenant.objects.create(name='Other alias store', slug='other-alias')
    with tenant_context(other):
        assert not Order.objects.filter(reference_query(prefix+'-00001')).exists()
        with pytest.raises(ValueError, match='current store'): assign_invoice_reference(order, '27-28', 2)

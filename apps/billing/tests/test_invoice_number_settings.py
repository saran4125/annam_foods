from datetime import date

import pytest
from apps.billing.models import Invoice, InvoiceSequence, InvoiceSeries
from apps.billing.services import allocate_number, financial_year, issue_bill, next_invoice_number, save_billing_settings
from apps.billing.tests.test_services import billing_order
from apps.owner.forms import BillingSettingsForm
from apps.tenancy.context import tenant_context
from apps.tenancy.models import BillingProfile, Tenant


def profile_data(profile, **changes):
    data = {field: getattr(profile, field) for field in BillingSettingsForm._meta.fields if field != 'next_invoice_number'}
    return {**data, **changes}


def test_owner_sets_start_and_all_sources_continue_without_renumbering_existing_invoices(billing_order):
    tenant, order = billing_order
    with tenant_context(tenant):
        profile = BillingProfile.objects.get(tenant=tenant)
        form = BillingSettingsForm(profile_data(profile, next_invoice_number=100, numbering_year=financial_year()), instance=profile)
        assert form.is_valid(), form.errors
        form.save()
        assert next_invoice_number() == 100 and not Invoice.objects.exists()
        first = issue_bill(order)
        assert first.number.endswith('/00100')
        assert issue_bill(order).pk == first.pk and next_invoice_number() == 101
        for channel, expected in [('web', 101), ('whatsapp', 102)]:
            order.pk = None; order.order_no = 'NUMBER-' + channel; order.channel = channel; order.external_ref = ''; order.save()
            assert issue_bill(order).number.endswith(f'/{expected:05d}')
        first.refresh_from_db(); assert first.number.endswith('/00100')
        # Ordinary settings saves must not reserve/reset any invoice numbers.
        form = BillingSettingsForm(profile_data(profile, legal_name='Updated name'), instance=profile)
        assert form.is_valid(), form.errors
        form.save(); assert next_invoice_number() == 103
        # New financial year retains the normal fresh counter; credits are independent.
        assert allocate_number(tenant, InvoiceSeries.CREDIT)[1] == 1
        assert allocate_number(tenant, day=date(2030, 4, 1))[1] == 1


def test_stale_number_or_rewind_cannot_reset_counter_or_partially_save_profile(billing_order):
    tenant, order = billing_order
    with tenant_context(tenant):
        profile = BillingProfile.objects.get(tenant=tenant)
        form = BillingSettingsForm(profile_data(profile, legal_name='Must not save', next_invoice_number=1), instance=profile)
        assert form.is_valid(), form.errors
        issue_bill(order)  # another staff member issues while this form is open
        with pytest.raises(ValueError, match='at least 2'):
            form.save()
        profile.refresh_from_db(); assert profile.legal_name != 'Must not save'
        assert next_invoice_number() == 2
        for value in [0, -1, '1.2', 'wrong', 2147483647]:
            form = BillingSettingsForm(profile_data(profile, next_invoice_number=value), instance=profile)
            assert not form.is_valid()
        with pytest.raises(ValueError, match='financial year has changed'):
            save_billing_settings(profile, next_number=100, numbering_year='20-21')
        with pytest.raises(ValueError, match='16 characters'):
            save_billing_settings(profile, next_number=2147483646)
        assert next_invoice_number() == 2


def test_invoice_start_is_scoped_to_store_and_issued_numbers_cannot_be_reused(billing_order):
    tenant, order = billing_order
    other = Tenant.objects.create(name='Other numbering', slug='other-numbering')
    with tenant_context(tenant):
        profile = BillingProfile.objects.get(tenant=tenant)
        issue_bill(order)
        # Even if the counter has been damaged/imported below issued numbers, do not reuse.
        InvoiceSequence.objects.filter(series='bill').update(next_no=1)
        with pytest.raises(ValueError, match='at least 2'):
            save_billing_settings(profile, next_number=1)
    with tenant_context(other):
        assert next_invoice_number() == 1
        with pytest.raises(ValueError, match='this store'):
            save_billing_settings(profile, next_number=500)
        own = BillingProfile.objects.get(tenant=other)
        save_billing_settings(own, next_number=500)
        assert next_invoice_number() == 500
    with tenant_context(tenant):
        assert next_invoice_number() == 2

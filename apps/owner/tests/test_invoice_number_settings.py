from apps.owner.tests.test_owner import kitchens, owner, signed_in, HOST, _billing_data
from apps.billing.services import financial_year, next_invoice_number
from apps.tenancy.context import tenant_context
from apps.tenancy.models import BillingProfile


def test_both_settings_pages_show_and_save_invoice_start_with_inline_rewind_errors(signed_in, kitchens):
    for path in ['/manage/billing/', '/billing/settings/']:
        page = signed_in.get(path, HTTP_HOST=HOST)
        assert page.status_code == 200 and b'Starting / next invoice number' in page.content
        assert b'numbering_year' in page.content
        with tenant_context(kitchens[0]):
            target = next_invoice_number() + 100
        data = {**_billing_data(), 'next_invoice_number': target, 'numbering_year': financial_year()}
        assert signed_in.post(path, data, HTTP_HOST=HOST).status_code == 302
        with tenant_context(kitchens[0]): assert next_invoice_number() == target
        data.update(next_invoice_number=1, legal_name='Do not persist')
        response = signed_in.post(path, data, HTTP_HOST=HOST)
        assert response.status_code == 200 and b'Numbers cannot be reused' in response.content
        assert BillingProfile.objects.get(tenant=kitchens[0]).legal_name != 'Do not persist'

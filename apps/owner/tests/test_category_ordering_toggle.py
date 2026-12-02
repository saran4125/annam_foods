from apps.owner.tests.test_owner import kitchens,owner,signed_in,HOST
from apps.catalog.models import MenuCategory
from apps.tenancy.context import tenant_context


def test_order_separately_switch_and_edit_form_are_distinct_from_visibility(signed_in,kitchens):
    with tenant_context(kitchens[0]):category=MenuCategory.objects.create(name='Festival',slug='festival')
    response=signed_in.post(f'/manage/categories/{category.pk}/toggle/',{'field':'order_separately'},HTTP_HOST=HOST)
    assert response.status_code==302
    category.refresh_from_db();assert category.order_separately and category.active
    page=signed_in.get('/manage/categories/?category_view=all',HTTP_HOST=HOST)
    assert b'Order separately: Festival' in page.content and b'name="field" value="order_separately"' in page.content
    edit=signed_in.get(f'/manage/categories/{category.pk}/',HTTP_HOST=HOST)
    assert b'name="order_separately"' in edit.content and b'Only products from this category' in edit.content
    assert signed_in.post(f'/manage/categories/{category.pk}/toggle/',{'field':'name'},HTTP_HOST=HOST).status_code==404
    signed_in.post(f'/manage/categories/{category.pk}/toggle/',HTTP_HOST=HOST)
    category.refresh_from_db();assert category.order_separately and not category.active
    with tenant_context(kitchens[1]):foreign=MenuCategory.objects.create(name='Foreign policy',slug='foreign')
    assert signed_in.post(f'/manage/categories/{foreign.pk}/toggle/',{'field':'order_separately'},HTTP_HOST=HOST).status_code==404

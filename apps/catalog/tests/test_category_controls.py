"""Category nesting and local display positions preserve independent catalog lists."""
import pytest
from django.core.exceptions import ValidationError
from apps.tenancy.context import tenant_context
from apps.catalog.models import MenuCategory, MenuItem
from apps.catalog.category_tree import set_subcategories
from apps.catalog.display_order import move, position
from apps.catalog.services import search_shop, shop_categories, shop_subcategories
from apps.owner.forms import CategoryForm, DishForm
from apps.owner.tests.test_owner import kitchens, owner, signed_in


def test_subcategories_keep_standalone_shelves_and_deduplicate_parent_products(kitchens):
    with tenant_context(kitchens[0]):
        parent = MenuCategory.objects.create(name='Pakshanams', slug='pakshanams')
        child = MenuCategory.objects.create(name='Vadagams', slug='vadagams')
        product = MenuItem.objects.create(name='Rice vadagam', price=20, fulfilment='courier', category=child, tags=['category:'+str(parent.pk)])
        set_subcategories(parent, [child])
        child.refresh_from_db()
        assert child.parent_id == parent.pk
        assert {c.pk for c in shop_categories()} == {parent.pk, child.pk}
        assert [c.pk for c in shop_subcategories(parent)] == [child.pk]
        assert list(search_shop(category=parent).values_list('pk', flat=True)) == [product.pk]
        form = CategoryForm(instance=parent)
        assert form.initial['subcategories'] == [child.pk]
        set_subcategories(parent, [])
        child.refresh_from_db()
        assert child.parent_id is None and MenuItem.objects.get(pk=product.pk).category_id == child.pk


def test_subcategory_cycles_and_foreign_store_links_are_rejected(kitchens):
    with tenant_context(kitchens[1]):
        foreign = MenuCategory.objects.create(name='Foreign', slug='foreign')
    with tenant_context(kitchens[0]):
        parent = MenuCategory.objects.create(name='Parent', slug='parent')
        child = MenuCategory.objects.create(name='Child', slug='child', parent=parent)
        with pytest.raises(ValidationError): set_subcategories(child, [parent])
        with pytest.raises(ValidationError): set_subcategories(parent, [parent])
        with pytest.raises(ValidationError): set_subcategories(parent, [foreign])
        child.refresh_from_db(); parent.refresh_from_db()
        assert child.parent_id == parent.pk and parent.parent_id is None


def test_category_positions_survive_other_category_and_global_shop_moves(kitchens):
    with tenant_context(kitchens[0]):
        category = MenuCategory.objects.create(name='Vathal & Vadagams', slug='vadagams')
        other = MenuCategory.objects.create(name='Podi', slug='podi')
        rows = [MenuItem.objects.create(name=f'Item {i}', price=20, fulfilment='courier', category=category, tags=['category:'+str(other.pk)], sort=i) for i in range(1, 4)]
        a,b,c = rows
        key='category:'+str(category.pk); other_key='category:'+str(other.pk)
        move(c, 2, group=key, previous_sort=c.sort)
        assert list(search_shop(category=category).values_list('pk', flat=True)) == [a.pk,c.pk,b.pk]
        c.refresh_from_db()
        assert position(c,key) == 2 and c.sort == 3
        move(b, 1, group=other_key, previous_sort=b.sort)
        move(b, 1, group='shop', previous_sort=b.sort)
        assert list(search_shop(category=category).values_list('pk', flat=True)) == [a.pk,c.pk,b.pk]
        form=DishForm(instance=c, display_category=category)
        assert form.initial['sort'] == 2
        # Simulate a full edit saving the same local rank; global legacy sort stays intact.
        MenuItem.objects.filter(pk=c.pk).update(sort=2)
        move(c, 2, group=key, previous_sort=3)
        c.refresh_from_db()
        assert c.sort == 3 and position(c,key) == 2
        b.refresh_from_db()
        assert position(b,other_key) == 1


def test_admin_saves_and_reopens_existing_subcategories(signed_in, kitchens):
    with tenant_context(kitchens[0]):
        parent = MenuCategory.objects.create(name='Parent', slug='parent')
        child = MenuCategory.objects.create(name='Existing child', slug='existing-child')
    url=f'/manage/categories/{parent.pk}/'
    response=signed_in.post(url, {'name':'Parent','slug':'parent','sort':1,'active':'on','subcategories':[child.pk]}, HTTP_HOST='annam.localhost')
    assert response.status_code == 302
    page=signed_in.get(url, HTTP_HOST='annam.localhost')
    assert page.context['form'].initial['subcategories'] == [child.pk]
    assert b'data-subcategory-search' in page.content
    with tenant_context(kitchens[0]):
        child.refresh_from_db()
        assert child.parent_id == parent.pk

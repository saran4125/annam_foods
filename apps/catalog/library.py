"""Master meal membership is independent from daily availability."""
from django.db import transaction
from django.db.models import Q
from apps.tenancy.context import get_current_tenant
from apps.tenancy.models import Tenant
from .models import MenuCategory, MenuItem, Slot

MEALS = {'breakfast': 'Breakfast', 'lunch': 'Lunch', 'dinner': 'Dinner'}
DEFAULTS = {**MEALS, 'shop': 'Shop'}

@transaction.atomic
def ensure_defaults():
    tenant = get_current_tenant()
    Tenant.objects.select_for_update().get(pk=tenant.pk)
    for sort, (key, name) in enumerate(DEFAULTS.items()):
        MenuCategory.objects.get_or_create(slug=key, defaults={'name': name, 'sort': sort})
        if key in MEALS:
            Slot.objects.get_or_create(key=key, defaults={'label': name, 'sort': sort, 'order_cutoff': '23:59:59'})

def meal_keys(item):
    if item.fulfilment != 'scheduled':
        return []
    if 'meals:assigned' in (item.tags or []):
        return [key for key in MEALS if 'meal:' + key in item.tags]
    keys = {row.slot.key for row in item.schedule.all()}
    if item.category_id and item.category.slug in MEALS:
        keys.add(item.category.slug)
    return [key for key in MEALS if key in keys]

def for_meal(items, key):
    return items.filter(Q(tags__contains=['meal:' + key]) | (~Q(tags__contains=['meals:assigned']) & (Q(schedule__slot__key=key) | Q(category__slug=key)))).distinct()

def category_items(category):
    if category.slug in MEALS:
        return for_meal(MenuItem.objects.filter(fulfilment='scheduled'), category.slug)
    if category.slug == 'shop':
        return MenuItem.objects.filter(fulfilment='courier')
    from .services import category_family_ids
    return MenuItem.objects.filter(category_membership(category_family_ids(category)))


@transaction.atomic
def remove_category(category):
    """Delete a shelf, preserving its products, stock and historical snapshots."""
    from django.core.exceptions import ValidationError
    tenant=get_current_tenant()
    if category.tenant_id != tenant.pk:
        raise ValidationError('Choose a category from this store.')
    Tenant.objects.select_for_update().get(pk=tenant.pk)
    if category.slug in DEFAULTS:
        raise ValidationError('Default categories stay available. Use the visibility switch to hide one.')
    MenuItem.objects.filter(category=category).update(category=None)
    MenuCategory.objects.filter(parent=category).update(parent=None)
    tag = 'category:' + str(category.pk)
    for item in MenuItem.objects.filter(tags__contains=[tag]):
        item.tags = [value for value in item.tags if value != tag]
        item.save(update_fields=['tags'])
    category.delete()


def category_membership(category_ids):
    """Additional shelves share the existing catalog tags without moving a product."""
    ids = set(category_ids)
    condition = Q(category_id__in=ids)
    for pk in ids:
        condition |= Q(tags__contains=['category:' + str(pk)])
    return condition


def belongs_to_family(item, category_ids):
    return item.category_id in category_ids or any(
        'category:' + str(pk) in (item.tags or []) for pk in category_ids
    )


@transaction.atomic
def add_category_items(category, item_ids):
    from django.core.exceptions import ValidationError
    if category.tenant_id != get_current_tenant().pk:
        raise ValidationError('Choose a category from this store.')
    try:
        ids = {int(value) for value in item_ids}
    except (ValueError, TypeError):
        raise ValidationError('Choose valid items from this store.')
    if not ids:
        raise ValidationError('Select at least one item.')
    Tenant.objects.select_for_update().get(pk=category.tenant_id)
    items = list(MenuItem.objects.select_for_update(of=('self',)).filter(pk__in=ids).select_related('category').prefetch_related('schedule__slot'))
    if len(items) != len(ids):
        raise ValidationError('Choose valid items from this store.')
    if category.slug == 'shop' and any(item.fulfilment != 'courier' for item in items):
        raise ValidationError('Only shop products can be added to Shop.')
    if category.slug in MEALS and any(item.fulfilment != 'scheduled' for item in items):
        raise ValidationError('Choose meal dishes for this meal category.')
    for item in items:
        tags = list(item.tags or [])
        if category.slug in MEALS:
            keys = set(meal_keys(item)) | {category.slug}
            tags = [tag for tag in tags if tag != 'meals:assigned' and not tag.startswith('meal:')]
            tags += ['meals:assigned'] + ['meal:' + key for key in MEALS if key in keys]
        elif category.slug != 'shop':
            tag = 'category:' + str(category.pk)
            if tag not in tags:
                tags.append(tag)
        if tags != item.tags:
            item.tags = tags
            item.save(update_fields=['tags'])
    return len(items)

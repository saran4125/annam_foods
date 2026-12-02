"""Exclusive-category ordering uses the same membership as the admin library."""
from .models import MenuCategory
from .library import category_items


def category_order_groups(item_ids):
    ids = set(item_ids)
    result = {pk: [] for pk in ids}
    if not ids:
        return result
    for category in MenuCategory.objects.filter(order_separately=True):
        members = category_items(category).filter(pk__in=ids).values_list('pk', flat=True)
        group = {'id': category.pk, 'name': category.name}
        for pk in members:
            result[pk].append(group)
    return result


def validate_category_order(item_ids):
    from apps.orders.services import OrderError
    ids = set(item_ids)
    if len(ids) < 2:
        return
    groups = category_order_groups(ids)
    rules = {group['id']: group['name'] for values in groups.values() for group in values}
    for rule, name in rules.items():
        if any(not any(group['id'] == rule for group in values) for values in groups.values()):
            raise OrderError(f'“{name}” must be ordered separately. Choose only products from this category, or place a separate order.')

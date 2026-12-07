"""Validated edits to the existing category tree; categories keep standalone URLs."""
from django.core.exceptions import ValidationError
from django.db import transaction
from apps.tenancy.context import get_current_tenant
from apps.tenancy.models import Tenant
from .models import MenuCategory


@transaction.atomic
def set_subcategories(category, selected):
    tenant = get_current_tenant()
    if category.tenant_id != tenant.pk:
        raise ValidationError("Choose a category from this store.")
    Tenant.objects.select_for_update().get(pk=tenant.pk)
    rows = list(MenuCategory.objects.all())
    parents = {row.pk: row.parent_id for row in rows}
    ids = {child.pk for child in selected}
    if category.pk not in parents or not ids.issubset(parents) or any(child.tenant_id != tenant.pk for child in selected):
        raise ValidationError("Choose subcategories from this store.")
    for pk, parent in list(parents.items()):
        if parent == category.pk:
            parents[pk] = None
    for pk in ids:
        parents[pk] = category.pk
    for start in parents:
        seen = set()
        node = start
        while node is not None:
            if node in seen:
                raise ValidationError("A category cannot contain itself or one of its ancestors.")
            seen.add(node)
            node = parents.get(node)
    for row in rows:
        if row.parent_id != parents[row.pk]:
            MenuCategory.objects.filter(pk=row.pk).update(parent_id=parents[row.pk])

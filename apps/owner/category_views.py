"""Category item management reuses the catalog controls within a fixed category."""
from django.shortcuts import get_object_or_404, render, redirect
from django.contrib import messages
from django.core.exceptions import ValidationError
from django.urls import reverse
from django.views.decorators.http import require_http_methods
from django.views.decorators.http import require_POST
from apps.catalog.library import category_items
from apps.catalog.models import MenuCategory, MenuItem
from apps.catalog.services import category_family_ids
from .access import owner_required
from . import views


def selected_category(pk, item_pk=None):
    category = get_object_or_404(MenuCategory, pk=pk)
    if item_pk is not None:
        get_object_or_404(category_items(category), pk=item_pk)
    return category


@owner_required
def items(request, pk):
    return views.resource_list(request, 'dishes', category=selected_category(pk))


@owner_required
@require_http_methods(['GET', 'POST'])
def item_new(request, pk):
    from apps.catalog.library import DEFAULTS, meal_keys, add_category_items
    category = selected_category(pk)
    error = ''
    selected = request.POST.getlist('items') if request.method == 'POST' else []
    if request.method == 'POST':
        try:
            count = add_category_items(category, selected)
        except ValidationError as exc:
            error = ' '.join(exc.messages)
        else:
            messages.success(request, f'{count} selected items added to {category.name}.')
            return redirect('owner:category_items', pk=pk)
    existing = set(category_items(category).values_list('pk', flat=True))
    rows = []
    for item in MenuItem.objects.select_related('category').prefetch_related('schedule__slot'):
        keys = meal_keys(item) if item.fulfilment == 'scheduled' else ['shop']
        if keys:
            rows.append({'item': item, 'groups': ' '.join(keys), 'existing': item.pk in existing,
                         'selected': str(item.pk) in selected})
    tabs = [{'key': key, 'label': label, 'count': sum(key in row['groups'].split() for row in rows)}
            for key, label in DEFAULTS.items()]
    return render(request, 'owner/category_picker.html', {
        'category': category, 'rows': rows, 'tabs': tabs, 'error': error,
        'return_url': reverse('owner:category_items', args=[pk]),
    }, status=422 if error else 200)


@owner_required
def item_edit(request, pk, item_pk):
    return views.resource_edit(request, 'dishes', pk=item_pk, category=selected_category(pk, item_pk))


@owner_required
def item_delete(request, pk, item_pk):
    return views.resource_delete(request, 'dishes', pk=item_pk, category=selected_category(pk, item_pk))


@owner_required
@require_POST
def item_toggle(request, pk, item_pk):
    category = selected_category(pk, item_pk)
    return views.resource_toggle(request, 'dishes', pk=item_pk, category=category)

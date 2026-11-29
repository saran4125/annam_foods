"""Primary invoice metadata for staff order lists; credit notes stay separate."""
from django.db.models import OuterRef, Subquery, F
from .models import Invoice

SORTS = [('recent','Newest orders'), ('invoice','Invoice number: first to last'), ('-invoice','Invoice number: last to first')]


def invoice_orders(queryset, sort='recent'):
    primary = Invoice.objects.filter(order_id=OuterRef('pk')).exclude(kind='credit_note').order_by('pk')
    queryset = queryset.annotate(**{alias:Subquery(primary.values(field)[:1]) for alias,field in
        [('staff_invoice_id','pk'),('staff_invoice_number','number'),('staff_invoice_year','financial_year'),('staff_invoice_sequence','sequence_no')]})
    if sort in ('invoice','-invoice'):
        reverse = sort == '-invoice'
        expressions=[F(name).desc(nulls_last=True) if reverse else F(name).asc(nulls_last=True)
            for name in ('staff_invoice_year','staff_invoice_sequence')]
        return queryset.order_by(*expressions,'pk')
    return queryset.order_by('-placed_at','-pk')

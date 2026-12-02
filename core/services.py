from .models import Invoice
from collections import defaultdict


def normalize(value):
    return value.strip().casefold()


def build_invoice_comparison(invoice):
    expected_map = defaultdict(int)
    delivered_map = defaultdict(int)

    article_names = {}
    unit_labels = {}

    linked_deliveries = list(invoice.delivery_notes.all())

    # Aggregate expected quantities
    for item in invoice.items.all():
        unit_key = normalize(item.unit)
        key = (normalize(item.item_name), unit_key)

        expected_map[key] += item.quantity

        article_names.setdefault(key, item.item_name.strip())
        unit_labels.setdefault(unit_key, item.unit.strip())

    # Aggregate delivered quantities
    for delivery in linked_deliveries:
        for item in delivery.items.all():
            unit_key = normalize(item.unit)
            key = (normalize(item.item_name), unit_key)

            delivered_map[key] += item.quantity

            article_names.setdefault(key, item.item_name.strip())
            unit_labels.setdefault(unit_key, item.unit.strip())

    # Include expected and unexpected articles
    all_keys = dict.fromkeys([
        *expected_map.keys(),
        *delivered_map.keys(),
    ])

    item_results = []
    total_expected = defaultdict(int)
    total_delivered = defaultdict(int)

    for key in all_keys:
        expected = expected_map.get(key, 0)
        delivered = delivered_map.get(key, 0)
        difference = delivered - expected

        unit = unit_labels[key[1]]

        if delivered > expected:
            status = 'Differenz'
        elif delivered == 0:
            status = 'Offen'
        elif delivered == expected:
            status = 'Abgeschlossen'
        else:
            status = 'In Bearbeitung'

        total_expected[unit] += expected
        total_delivered[unit] += delivered

        item_results.append({
            'item_name': article_names[key],
            'expected_quantity': expected,
            'delivered_quantity': delivered,
            'difference': difference,
            'unit': unit,
            'status': status,
        })

    # Determine overall invoice status
    if any(item['status'] == 'Differenz' for item in item_results):
        invoice_status = 'difference'

    elif not item_results:
        invoice_status = 'open'

    elif all(item['status'] == 'Abgeschlossen'
             for item in item_results):
        invoice_status = 'complete'

    elif any(item['delivered_quantity'] > 0
             for item in item_results):
        invoice_status = 'partial'

    else:
        invoice_status = 'open'

    return {
        'invoice': invoice,
        'invoice_status': invoice_status,
        'deliveries': linked_deliveries,
        'items': item_results,
        'total_expected': dict(total_expected),
        'total_delivered': dict(total_delivered),
        'total_difference': {
            unit: total_delivered[unit] - total_expected[unit]
            for unit in total_expected
        },
    }

def refresh_invoice_status(invoice_id, using='default'):
    if invoice_id is None:
        return

    invoice = Invoice.objects.using(using).prefetch_related(
        'items',
        'delivery_notes__items'
    ).filter(pk=invoice_id).first()

    if invoice is None:
        return

    result = build_invoice_comparison(invoice)
    new_status = result['invoice_status']

    if invoice.status != new_status:
        Invoice.objects.using(using).filter(
            pk=invoice_id
        ).update(status=new_status)
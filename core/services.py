from django.db import transaction
from django.core.exceptions import ValidationError

from .models import Invoice, DeliveryItem, StockItem, StockMovement
from collections import defaultdict

from django.db.models import Sum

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

@transaction.atomic
def synchronize_stock(user=None):
    delivered_quantities = defaultdict(int)
    article_labels = {}

    # Aggregate all recorded delivery positions
    for item in DeliveryItem.objects.all():
        key = (
            normalize(item.item_name),
            normalize(item.unit)
        )

        delivered_quantities[key] += item.quantity

        article_labels.setdefault(
            key,
            (item.item_name.strip(), item.unit.strip())
        )

    # Load existing stock articles
    existing_stock = {}

    for stock in StockItem.objects.select_for_update():
        key = (
            normalize(stock.item_name),
            normalize(stock.unit)
        )

        if key in existing_stock:
            raise ValidationError(
                'Doppelte Lagerartikel müssen zuerst bereinigt werden.'
            )

        existing_stock[key] = stock

    # Create missing stock articles
    for key in delivered_quantities:
        if key not in existing_stock:
            name, unit = article_labels[key]

            existing_stock[key] = StockItem.objects.create(
                item_name=name,
                unit=unit,
                current_quantity=0
            )

    # Synchronize stock and movement history
    for key, stock in existing_stock.items():
        delivered = delivered_quantities.get(key, 0)

        recorded_receipts = 0
        manual_changes = 0

        for movement in stock.movements.all():
            if movement.movement_type == 'goods_receipt':
                recorded_receipts += movement.quantity_change
            else:
                manual_changes += movement.quantity_change

        receipt_difference = delivered - recorded_receipts

        # Record only the difference
        if receipt_difference != 0:
            StockMovement.objects.create(
                stock_item=stock,
                movement_type='goods_receipt',
                quantity_change=receipt_difference,
                reason='Automatischer Abgleich der Liefermengen',
                created_by=user
            )

        # Preserve manual corrections, damages and returns
        new_quantity = delivered + manual_changes

        if stock.current_quantity != new_quantity:
            stock.current_quantity = new_quantity

            stock.save(
                update_fields=[
                    'current_quantity',
                    'updated_at'
                ]
            )
@transaction.atomic
def recalculate_stock_from_movements(stock_id):
    stock = StockItem.objects.select_for_update().get(
        pk=stock_id
    )

    total = stock.movements.aggregate(
        total=Sum('quantity_change')
    )['total'] or 0

    if stock.current_quantity != total:
        stock.current_quantity = total

        stock.save(
            update_fields=[
                'current_quantity',
                'updated_at'
            ]
        )

    return stock
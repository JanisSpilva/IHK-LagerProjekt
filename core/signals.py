
from django.db.models.signals import (
    pre_save,
    post_save,
    pre_delete,
    post_delete,
)

from .models import InvoiceItem, DeliveryNote, DeliveryItem
from .services import refresh_invoice_status


def get_invoice_id(instance, using):
    if isinstance(instance, DeliveryItem):
        return DeliveryNote.objects.using(using).filter(
            pk=instance.delivery_note_id
        ).values_list('invoice_id', flat=True).first()

    return instance.invoice_id


def remember_previous_invoice(
    sender, instance, using, raw=False, **kwargs
):
    if raw:
        return

    instance._previous_invoice_id = None

    if instance.pk is not None:
        previous = sender.objects.using(using).filter(
            pk=instance.pk
        ).first()

        if previous is not None:
            instance._previous_invoice_id = get_invoice_id(
                previous, using
            )


def update_related_invoices(
    sender, instance, using, signal, raw=False, **kwargs
):
    if raw:
        return

    invoice_ids = {
        getattr(instance, '_previous_invoice_id', None)
    }

    if signal is post_save:
        current = sender.objects.using(using).filter(
            pk=instance.pk
        ).first()

        if current is not None:
            invoice_ids.add(get_invoice_id(current, using))

    for invoice_id in invoice_ids:
        refresh_invoice_status(invoice_id, using)


for model in (InvoiceItem, DeliveryNote, DeliveryItem):
    pre_save.connect(remember_previous_invoice, sender=model)
    pre_delete.connect(remember_previous_invoice, sender=model)

    post_save.connect(update_related_invoices, sender=model)
    post_delete.connect(update_related_invoices, sender=model)

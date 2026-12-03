from django.contrib import admin
from django import forms
from django.core.files.uploadedfile import UploadedFile
from .validators import validate_document
from .models import Invoice, InvoiceItem, DeliveryNote, DeliveryItem, StockItem, StockMovement

class InvoiceAdminForm(forms.ModelForm):

    class Meta:
        model = Invoice
        fields = '__all__'

    def clean_file(self):
        file = self.cleaned_data.get('file')

        if isinstance(file, UploadedFile):
            validate_document(file)

        return file


class DeliveryNoteAdminForm(forms.ModelForm):

    class Meta:
        model = DeliveryNote
        fields = '__all__'

    def clean_file(self):
        file = self.cleaned_data.get('file')

        if isinstance(file, UploadedFile):
            validate_document(file)

        return file
    
class InvoiceItemInline(admin.TabularInline):
    model = InvoiceItem
    extra = 1


class DeliveryItemInline(admin.TabularInline):
    model = DeliveryItem
    extra = 1


@admin.register(Invoice)
class InvoiceAdmin(admin.ModelAdmin):
    readonly_fields = ('status',)
    form = InvoiceAdminForm
    list_display = ('invoice_number', 'supplier_name', 'invoice_date', 'status')
    inlines = [InvoiceItemInline]


@admin.register(DeliveryNote)
class DeliveryNoteAdmin(admin.ModelAdmin):
    form = DeliveryNoteAdminForm
    list_display = ('delivery_number', 'supplier_name', 'delivery_date')
    inlines = [DeliveryItemInline]


@admin.register(StockItem)
class StockItemAdmin(admin.ModelAdmin):
    list_display = (
        'item_name',
        'current_quantity',
        'unit',
        'updated_at'
    )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(StockMovement)
class StockMovementAdmin(admin.ModelAdmin):
    list_display = (
        'stock_item',
        'movement_type',
        'quantity_change',
        'created_at'
    )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
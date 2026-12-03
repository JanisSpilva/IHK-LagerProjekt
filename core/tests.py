
from datetime import date

from django.test import TestCase
from django.contrib.auth import get_user_model
from django.urls import reverse

from .models import (
    Invoice,
    InvoiceItem,
    DeliveryNote,
    DeliveryItem,
    StockItem,
    StockMovement,
)

from .services import (
    build_invoice_comparison,
    synchronize_stock,
    recalculate_stock_from_movements,
)

from io import BytesIO
from openpyxl import load_workbook


class BusinessLogicTests(TestCase):

    def setUp(self):
        self.invoice = Invoice.objects.create(
            invoice_number='TEST-001',
            supplier_name='Testlieferant',
            invoice_date=date.today()
        )

        InvoiceItem.objects.create(
            invoice=self.invoice,
            item_name='Schrauben',
            quantity=100,
            unit='Stk',
            net_price=1
        )

    def create_delivery(self, number, quantity,
                        article='Schrauben', unit='Stk'):

        delivery = DeliveryNote.objects.create(
            invoice=self.invoice,
            delivery_number=number,
            supplier_name='Testlieferant',
            delivery_date=date.today()
        )

        return DeliveryItem.objects.create(
            delivery_note=delivery,
            item_name=article,
            quantity=quantity,
            unit=unit
        )

    def test_open_invoice(self):
        result = build_invoice_comparison(self.invoice)

        self.assertEqual(
            result['invoice_status'], 'open'
        )

    def test_partial_delivery(self):
        self.create_delivery('LS-001', 60)

        self.invoice.refresh_from_db()

        self.assertEqual(
            self.invoice.status, 'partial'
        )

    def test_multiple_deliveries(self):
        self.create_delivery('LS-001', 60)
        self.create_delivery('LS-002', 40)

        self.invoice.refresh_from_db()

        self.assertEqual(
            self.invoice.status, 'complete'
        )

    def test_overdelivery(self):
        self.create_delivery('LS-001', 120)

        self.invoice.refresh_from_db()

        self.assertEqual(
            self.invoice.status, 'difference'
        )

    def test_different_units(self):
        self.create_delivery('LS-001', 100, unit='kg')

        self.invoice.refresh_from_db()

        self.assertEqual(
            self.invoice.status, 'difference'
        )

    def test_unexpected_article(self):
        self.create_delivery('LS-001', 100)
        self.create_delivery('LS-002', 20, article='Muttern')

        self.invoice.refresh_from_db()

        self.assertEqual(
            self.invoice.status, 'difference'
        )

    def test_delivery_deletion(self):
        item = self.create_delivery('LS-001', 100)

        self.invoice.refresh_from_db()
        self.assertEqual(self.invoice.status, 'complete')

        item.delete()

        self.invoice.refresh_from_db()
        self.assertEqual(self.invoice.status, 'open')

    def test_stock_synchronization(self):
        self.create_delivery('LS-001', 100)

        synchronize_stock()

        stock = StockItem.objects.get(
            item_name='Schrauben',
            unit='Stk'
        )

        self.assertEqual(stock.current_quantity, 100)

    def test_repeated_stock_synchronization(self):
        self.create_delivery('LS-001', 100)

        synchronize_stock()
        synchronize_stock()
        synchronize_stock()

        stock = StockItem.objects.get(
            item_name='Schrauben',
            unit='Stk'
        )

        self.assertEqual(stock.current_quantity, 100)

        self.assertEqual(
            stock.movements.filter(
                movement_type='goods_receipt'
            ).count(),
            1
        )

    def test_manual_correction_preserved(self):
        self.create_delivery('LS-001', 100)

        synchronize_stock()

        stock = StockItem.objects.get(
            item_name='Schrauben',
            unit='Stk'
        )

        StockMovement.objects.create(
            stock_item=stock,
            movement_type='damage',
            quantity_change=-10,
            reason='Beschädigte Ware'
        )

        recalculate_stock_from_movements(stock.pk)
        synchronize_stock()

        stock.refresh_from_db()

        self.assertEqual(stock.current_quantity, 90)

    def test_delivery_quantity_change(self):
        item = self.create_delivery('LS-001', 100)

        synchronize_stock()

        item.quantity = 70
        item.save()

        synchronize_stock()

        stock = StockItem.objects.get(
            item_name='Schrauben',
            unit='Stk'
        )

        self.assertEqual(stock.current_quantity, 70)

    def test_stock_after_delivery_deletion(self):
        item = self.create_delivery('LS-001', 100)

        synchronize_stock()

        item.delete()

        synchronize_stock()

        stock = StockItem.objects.get(
            item_name='Schrauben',
            unit='Stk'
        )

        self.assertEqual(stock.current_quantity, 0)


class SecurityTests(TestCase):

    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username='testuser',
            password='TemporaryTestPassword123!'
        )

    def test_login_required(self):
        response = self.client.get(
            reverse('stock_list')
        )

        self.assertRedirects(
            response,
            '/login/?next=/stock/'
        )

    def test_authenticated_access(self):
        self.client.force_login(self.user)

        response = self.client.get(
            reverse('stock_list')
        )

        self.assertEqual(response.status_code, 200)

    def test_stock_update_requires_post(self):
        self.client.force_login(self.user)

        response = self.client.get(
            reverse('apply_stock_from_deliveries')
        )

        self.assertEqual(response.status_code, 405)


class ExcelExportTests(TestCase):

    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username='exportuser',
            password='TemporaryTestPassword123!'
        )

        self.client.force_login(self.user)

    def test_invoice_export_prevents_formulas(self):
        Invoice.objects.create(
            invoice_number='=1+1',
            supplier_name='Testlieferant',
            invoice_date=date.today()
        )

        response = self.client.get(
            reverse('export_invoices_excel')
        )

        self.assertEqual(response.status_code, 200)

        workbook = load_workbook(
            BytesIO(response.content)
        )

        cell = workbook.active['A2']

        self.assertEqual(cell.value, '=1+1')
        self.assertEqual(cell.data_type, 's')

    def test_stock_export_prevents_formulas(self):
        StockItem.objects.create(
            item_name='=1+1',
            current_quantity=100,
            unit='Stk'
        )

        response = self.client.get(
            reverse('export_stock_excel')
        )

        self.assertEqual(response.status_code, 200)

        workbook = load_workbook(
            BytesIO(response.content)
        )

        sheet = workbook.active

        self.assertEqual(sheet['A2'].value, '=1+1')
        self.assertEqual(sheet['A2'].data_type, 's')
        self.assertEqual(sheet['B2'].value, 100)
        self.assertEqual(sheet['B2'].data_type, 'n')
        self.assertEqual(sheet['C2'].value, 'Stk')

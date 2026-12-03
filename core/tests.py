from tempfile import TemporaryDirectory
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.exceptions import ValidationError
from django.test import override_settings
from PIL import Image

from .validators import validate_document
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


class DocumentValidationTests(TestCase):

    def test_pdf_signature_accepted(self):
        file = SimpleUploadedFile(
            'rechnung.pdf',
            b'%PDF-1.4\nTest document',
            content_type='application/pdf'
        )

        validate_document(file)

    def test_valid_png_accepted(self):
        buffer = BytesIO()

        Image.new('RGB', (10, 10)).save(
            buffer, format='PNG'
        )

        file = SimpleUploadedFile(
            'rechnung.png',
            buffer.getvalue(),
            content_type='image/png'
        )

        validate_document(file)

    def test_invalid_extension_rejected(self):
        file = SimpleUploadedFile(
            'rechnung.txt',
            b'Test document'
        )

        with self.assertRaises(ValidationError):
            validate_document(file)

    def test_fake_pdf_rejected(self):
        file = SimpleUploadedFile(
            'rechnung.pdf',
            b'This is not a PDF',
            content_type='application/pdf'
        )

        with self.assertRaises(ValidationError):
            validate_document(file)

    def test_fake_image_rejected(self):
        file = SimpleUploadedFile(
            'rechnung.png',
            b'This is not an image',
            content_type='image/png'
        )

        with self.assertRaises(ValidationError):
            validate_document(file)

    def test_oversized_file_rejected(self):
        file = SimpleUploadedFile(
            'rechnung.pdf',
            b'%PDF-1.4' + b'0' * (10 * 1024 * 1024),
            content_type='application/pdf'
        )

        with self.assertRaises(ValidationError):
            validate_document(file)

class ProtectedDocumentTests(TestCase):

    def setUp(self):
        self.temp_media = TemporaryDirectory()
        self.addCleanup(self.temp_media.cleanup)

        self.media_settings = override_settings(
            MEDIA_ROOT=self.temp_media.name
        )

        self.media_settings.enable()
        self.addCleanup(self.media_settings.disable)

        self.user = get_user_model().objects.create_user(
            username='documentuser',
            password='TemporaryTestPassword123!'
        )

        self.invoice = Invoice.objects.create(
            invoice_number='SEC-001',
            supplier_name='Testlieferant',
            invoice_date=date.today(),
            file=SimpleUploadedFile(
                'rechnung.pdf',
                b'%PDF-1.4\nTest document',
                content_type='application/pdf'
            )
        )

        self.delivery = DeliveryNote.objects.create(
            invoice=self.invoice,
            delivery_number='SEC-LS-001',
            supplier_name='Testlieferant',
            delivery_date=date.today(),
            file=SimpleUploadedFile(
                'lieferschein.pdf',
                b'%PDF-1.4\nTest delivery',
                content_type='application/pdf'
            )
        )

    def test_invoice_download_requires_login(self):
        response = self.client.get(
            reverse(
                'invoice_file',
                args=[self.invoice.pk]
            )
        )

        self.assertEqual(response.status_code, 302)
        self.assertTrue(
            response.url.startswith('/login/')
        )

    def test_authenticated_invoice_download(self):
        self.client.force_login(self.user)

        response = self.client.get(
            reverse(
                'invoice_file',
                args=[self.invoice.pk]
            )
        )

        self.assertEqual(response.status_code, 200)

        self.assertIn(
            'attachment',
            response['Content-Disposition']
        )

        self.assertEqual(
            response['X-Content-Type-Options'],
            'nosniff'
        )

        self.assertEqual(
            b''.join(response.streaming_content),
            b'%PDF-1.4\nTest document'
        )

    def test_delivery_download_requires_login(self):
        response = self.client.get(
            reverse(
                'delivery_file',
                args=[self.delivery.pk]
            )
        )

        self.assertEqual(response.status_code, 302)
        self.assertTrue(
            response.url.startswith('/login/')
        )

    def test_authenticated_delivery_download(self):
        self.client.force_login(self.user)

        response = self.client.get(
            reverse(
                'delivery_file',
                args=[self.delivery.pk]
            )
        )

        self.assertEqual(response.status_code, 200)

        self.assertIn(
            'attachment',
            response['Content-Disposition']
        )

        self.assertEqual(
            b''.join(response.streaming_content),
            b'%PDF-1.4\nTest delivery'
        )

    def test_direct_media_access_blocked(self):
        self.client.force_login(self.user)

        response = self.client.get(
            self.invoice.file.url
        )

        self.assertEqual(response.status_code, 404)

class XSSProtectionTests(TestCase):

    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username='securityuser',
            password='TemporaryTestPassword123!'
        )

        self.client.force_login(self.user)

    def test_invoice_delete_escapes_html(self):
        payload = '<script>alert(1)</script>'

        invoice = Invoice.objects.create(
            invoice_number=payload,
            supplier_name='Testlieferant',
            invoice_date=date.today()
        )

        response = self.client.get(
            reverse('invoice_delete', args=[invoice.pk])
        )

        self.assertEqual(response.status_code, 200)

        self.assertNotContains(response, payload)

        self.assertContains(
            response,
            '&lt;script&gt;alert(1)&lt;/script&gt;'
        )


import os
import re
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory


BASE_DIR = Path(__file__).resolve().parent
BACKUP_DIR = BASE_DIR / 'backups'

backups = sorted([
    folder for folder in BACKUP_DIR.iterdir()
    if folder.is_dir()
    and re.fullmatch(r'\d{8}_\d{6}', folder.name)
])

if not backups:
    raise RuntimeError('Keine Sicherung gefunden.')

latest_backup = backups[-1]

print('Backup:', latest_backup.name)

with TemporaryDirectory(
    prefix='restore_test_',
    dir=BACKUP_DIR
) as temporary_directory:

    restore_dir = Path(temporary_directory)

    shutil.copy2(
        latest_backup / 'db.sqlite3',
        restore_dir / 'db.sqlite3'
    )

    if (latest_backup / 'media').exists():
        shutil.copytree(
            latest_backup / 'media',
            restore_dir / 'media'
        )
    else:
        (restore_dir / 'media').mkdir()

    os.environ['DJANGO_SETTINGS_MODULE'] = 'config.settings'

    from django.conf import settings

    settings.DATABASES['default']['NAME'] = (
        restore_dir / 'db.sqlite3'
    )

    settings.MEDIA_ROOT = restore_dir / 'media'

    import django
    django.setup()

    from django.db import connection
    from core.models import (
        Invoice,
        InvoiceItem,
        DeliveryNote,
        DeliveryItem,
        StockItem,
        StockMovement,
    )

    try:
        with connection.cursor() as cursor:
            cursor.execute('PRAGMA integrity_check')
            integrity = cursor.fetchall()

        print('Database integrity:', integrity)

        print('Invoices:', Invoice.objects.count())
        print('Invoice items:', InvoiceItem.objects.count())
        print('Delivery notes:', DeliveryNote.objects.count())
        print('Delivery items:', DeliveryItem.objects.count())
        print('Stock items:', StockItem.objects.count())
        print('Stock movements:', StockMovement.objects.count())

        missing_files = 0
        document_count = 0

        for model in (Invoice, DeliveryNote):
            for record in model.objects.all():
                if record.file:
                    document_count += 1

                    if not record.file.storage.exists(
                        record.file.name
                    ):
                        missing_files += 1

        print('Referenced documents:', document_count)
        print('Missing documents:', missing_files)

        if integrity != [('ok',)] or missing_files:
            raise RuntimeError(
                'Wiederherstellungstest fehlgeschlagen.'
            )

        print('RESTORE TEST PASSED')

    finally:
        connection.close()

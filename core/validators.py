from pathlib import Path
from io import BytesIO

from django.core.exceptions import ValidationError
from PIL import Image


def validate_document(file):
    allowed_extensions = ['.pdf', '.jpg', '.jpeg', '.png']
    extension = Path(file.name).suffix.lower()

    if extension not in allowed_extensions:
        raise ValidationError(
            'Nur PDF-, JPG-, JPEG- und PNG-Dateien sind erlaubt.'
        )

    if file.size > 10 * 1024 * 1024:
        raise ValidationError(
            'Die Datei darf maximal 10 MB groß sein.'
        )

    try:
        file.seek(0)
        data = file.read()

        if extension == '.pdf':
            if not data.startswith(b'%PDF-'):
                raise ValidationError(
                    'Die Datei ist keine gültige PDF-Datei.'
                )

        else:
            expected_format = (
                'PNG' if extension == '.png' else 'JPEG'
            )

            with Image.open(BytesIO(data)) as image:
                if image.format != expected_format:
                    raise ValidationError(
                        'Dateiformat und Dateiinhalt stimmen nicht überein.'
                    )

                if image.width * image.height > 20000000:
                    raise ValidationError(
                        'Die Bildauflösung ist zu groß.'
                    )

                image.verify()

    except (OSError, ValueError, Image.DecompressionBombError):
        raise ValidationError(
            'Die Datei ist beschädigt oder ungültig.'
        )

    finally:
        file.seek(0)
"""Printable BLS-D Academy enrollment sheets, on the supplied A4 original."""
from datetime import date
from io import BytesIO
from pathlib import Path

ACADEMY_CHECKBOXES = {
    'BLS-D / PBLS-D': (41, 493), 'Basic Trauma Care': (221, 493),
    'BLS-D Sanitario': (388, 493), 'PTC Base Laico': (41, 466),
    'PET First Aid': (221, 466), 'Pediatric First Aid': (388, 466),
}
ACADEMY_FIELDS = (
    ('first_name', 'Nome', 100), ('last_name', 'Cognome', 100),
    ('birth_date', 'Data di nascita', 10), ('birth_place', 'Luogo di nascita', 100),
    ('street', 'Indirizzo di residenza', 160), ('postal_code', 'CAP', 12),
    ('city', 'Comune di residenza', 100), ('province', 'Provincia', 60),
)
PHOTO_PROMPT = 'Invia la tua fototessera allo studio su WhatsApp al 380 631 7175 per il modulo Academy da firmare il giorno del corso.'


def participant_details(form):
    values = {}
    for key, label, limit in ACADEMY_FIELDS:
        value = form.get('academy_' + key, '').strip()
        if not value or len(value) > limit:
            raise ValueError(f'Completa il campo «{label}» del partecipante BLS-D.')
        values[key] = value
    try:
        if date.fromisoformat(values['birth_date']) > date.today():
            raise ValueError
    except ValueError:
        raise ValueError('Verifica la data di nascita del partecipante.') from None
    return values


def portrait_bytes(stream):
    from PIL import Image, ImageOps, UnidentifiedImageError
    try:
        raw = stream.read(8 * 1024 * 1024 + 1)
        if len(raw) > 8 * 1024 * 1024:
            raise ValueError('La foto supera 8 MB.')
        with Image.open(BytesIO(raw), formats=('JPEG', 'PNG', 'WEBP')) as photo:
            if photo.width * photo.height > 24_000_000:
                raise ValueError('La risoluzione della foto è troppo elevata.')
            portrait = ImageOps.fit(ImageOps.exif_transpose(photo).convert('RGB'), (408, 504))
            output = BytesIO()
            portrait.save(output, format='JPEG', quality=90)
            return output.getvalue()
    except (OSError, UnidentifiedImageError, Image.DecompressionBombError):
        raise ValueError('Carica una fototessera JPEG, PNG o WebP valida.') from None


def academy_pdf(course, registrations):
    from pypdf import PdfReader, PdfWriter
    from reportlab.lib.utils import ImageReader
    from reportlab.pdfbase.pdfmetrics import stringWidth
    from reportlab.pdfgen.canvas import Canvas

    original = PdfReader(Path(__file__).parent / 'resources' / 'blsd-academy-2025.pdf')
    writer = PdfWriter()
    for registration in registrations:
        buffer = BytesIO()
        canvas = Canvas(buffer, pagesize=(595, 842))

        def field(value, x, y, width):
            if value:
                size = min(10, 10 * width / max(1, stringWidth(value, 'Helvetica', 10)))
                canvas.setFont('Helvetica', size)
                canvas.drawString(x, y, value)

        data = registration.extra_dict().get('academy', {})
        full_name = ' '.join((data['first_name'], data['last_name'])) if data else registration.nome
        field(data.get('last_name') or (full_name if not data else ''), 102, 676, 218)
        field(data.get('first_name'), 378, 676, 183)
        birth_date = data.get('birth_date')
        field(date.fromisoformat(birth_date).strftime('%d/%m/%Y') if birth_date else '', 119, 645, 104)
        field(data.get('birth_place'), 270, 645, 178)
        field(data.get('street'), 87, 622, 361)
        field(data.get('postal_code'), 63, 600, 47)
        field(data.get('city'), 153, 600, 216)
        field(data.get('province'), 412, 600, 35)
        field(registration.telefono, 254, 577, 190)
        field(registration.email, 75, 556, 185)
        field(registration.codice_fiscale, 56, 533, 391)
        if registration.academy_photo:
            canvas.drawImage(ImageReader(BytesIO(registration.academy_photo)), 460, 530, 100, 124)
        choice = course.academy_type
        if choice:
            x, y = ACADEMY_CHECKBOXES.get(choice, (41, 419))
            canvas.setLineWidth(1.3)
            canvas.line(x-3, y-3, x+3, y+3)
            canvas.line(x-3, y+3, x+3, y-3)
            if choice not in ACADEMY_CHECKBOXES:
                field(choice, 120, 418, 396)
        field('Selene Campetta', 162, 239, 118)
        field(full_name, 102, 158, 180)
        field(choice, 221, 136, 169)
        field(full_name, 104, 83, 165)
        field(choice, 315, 59, 100)
        canvas.save()
        page = writer.add_blank_page(width=595, height=842)
        page.merge_page(original.pages[0])
        page.merge_page(PdfReader(buffer).pages[0])
    result = BytesIO()
    writer.write(result)
    return result.getvalue()

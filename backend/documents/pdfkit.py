"""Charte graphique commune a tous les PDF de la plateforme."""
import io
from xml.sax.saxutils import escape

import qrcode
from django.utils import timezone
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.utils import ImageReader, simpleSplit
from reportlab.pdfbase.pdfmetrics import stringWidth as c_width
from reportlab.pdfgen import canvas
from reportlab.platypus import (
    Flowable, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle,
)

BRAND = "Chinguett"
TAGLINE = "Manifestations scientifiques"

NAVY = colors.HexColor("#151E42")
GOLD = colors.HexColor("#C8A14A")
BLUE = colors.HexColor("#2563EB")
GREEN = colors.HexColor("#15803D")
ORANGE = colors.HexColor("#C2410C")
INK = colors.HexColor("#0F172A")
MUTED = colors.HexColor("#64748B")
LINE = colors.HexColor("#E2E8F0")
SOFT = colors.HexColor("#F6F7FB")
IVORY = colors.HexColor("#FBF8F1")
MIST = colors.HexColor("#B9C2E0")

MARGIN = 42
WIDTH = A4[0] - 2 * MARGIN
BAND = 150


def style(name, font="Helvetica", size=10, leading=None, color=INK, **extra):
    return ParagraphStyle(
        name, fontName=font, fontSize=size, leading=leading or size * 1.45,
        textColor=color, splitLongWords=True, **extra,
    )


STYLES = {
    "body": style("body"),
    "justified": style("justified", size=10, leading=15.5, alignment=TA_JUSTIFY),
    "small": style("small", size=8.5, color=MUTED),
    "note": style("note", size=8.5, color=MUTED, alignment=TA_CENTER),
    "label": style("label", "Helvetica-Bold", 7.5, 11, MUTED),
    "value": style("value", "Helvetica-Bold", 10.5, 15),
    "cell": style("cell", size=9.5, leading=13),
    "head": style("head", "Helvetica-Bold", 8.5, 12, colors.white),
    "h1": style("h1", "Times-Bold", 20, 25, NAVY, spaceAfter=6),
    "h2": style("h2", "Times-Bold", 14, 18, NAVY, spaceAfter=3),
    "authors": style("authors", "Times-Italic", 10.5, 14, BLUE),
    "amount": style("amount", "Times-Bold", 28, 34, NAVY),
}


def P(value, name="body"):
    return Paragraph(escape(str(value)), STYLES[name])


def when(value, fmt="%d/%m/%Y %H:%M"):
    return timezone.localtime(value).strftime(fmt) if value else ""


def period(event):
    if not event.start_date:
        return ""
    start = when(event.start_date, "%d/%m/%Y")
    end = when(event.end_date, "%d/%m/%Y")
    dates = start if start == end or not end else f"Du {start} au {end}"
    return " · ".join(part for part in (dates, event.location) if part)


def qr_image(url):
    buffer = io.BytesIO()
    qrcode.make(url, border=1).save(buffer, format="PNG")
    buffer.seek(0)
    return ImageReader(buffer)


def logo(c, x, y, size=30):
    c.setFillColor(GOLD)
    c.roundRect(x, y, size, size, size * 0.24, fill=1, stroke=0)
    c.setFillColor(NAVY)
    c.setFont("Times-Bold", size * 0.68)
    c.drawCentredString(x + size / 2, y + size * 0.27, "C")


def fit(text, font, size, width, max_lines, minimum=8):
    """Reduit le corps jusqu'a faire tenir le texte ; coupe en dernier recours."""
    text = str(text)
    while True:
        lines = simpleSplit(text, font, size, width) or [""]
        fits = len(lines) <= max_lines and all(
            c_width(line, font, size) <= width for line in lines
        )
        if fits or size <= minimum:
            break
        size -= 0.5
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        lines[-1] += "…"
    clipped = []
    for line in lines:
        while len(line) > 1 and c_width(line, font, size) > width:
            line = line[:-2] + "…"
        clipped.append(line)
    return size, clipped


def centred(c, text, x, y, width, font, size, color, max_lines=1, gap=1.2):
    """Ecrit un texte centre ; renvoie l'ordonnee de la ligne suivante."""
    size, lines = fit(text, font, size, width, max_lines)
    c.setFillColor(color)
    c.setFont(font, size)
    for line in lines:
        c.drawCentredString(x, y, line)
        y -= size * gap
    return y


def left(c, text, x, y, width, font, size, color, max_lines=1, gap=1.2):
    size, lines = fit(text, font, size, width, max_lines)
    c.setFillColor(color)
    c.setFont(font, size)
    for line in lines:
        c.drawString(x, y, line)
        y -= size * gap
    return y


# --- Documents A4 pagines -------------------------------------------------

class NumberedCanvas(canvas.Canvas):
    """Pied de page « Page x / y » ecrit une fois le total connu."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._pages = []

    def showPage(self):
        self._pages.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        total = len(self._pages)
        for number, state in enumerate(self._pages, 1):
            self.__dict__.update(state)
            if not getattr(self, "_is_cover", False):
                self._footer(number, total)
            super().showPage()
        super().save()

    def _footer(self, number, total):
        width = self._pagesize[0]
        self.setStrokeColor(LINE)
        self.setLineWidth(0.8)
        self.line(MARGIN, 36, width - MARGIN, 36)
        self.setFillColor(GOLD)
        self.rect(MARGIN, 35, 34, 2.4, fill=1, stroke=0)
        self.setFillColor(MUTED)
        self.setFont("Helvetica", 7.5)
        self.drawString(
            MARGIN, 23,
            f"{BRAND} · {TAGLINE} · édité le {when(timezone.now())}",
        )
        self.drawRightString(width - MARGIN, 23, f"Page {number} / {total}")


def first_band(c, kicker, title, subtitle):
    width, height = A4
    c.setFillColor(NAVY)
    c.rect(0, height - BAND, width, BAND, fill=1, stroke=0)
    # Motif decoratif
    c.saveState()
    clip = c.beginPath()
    clip.rect(0, height - BAND, width, BAND)
    c.clipPath(clip, stroke=0, fill=0)
    c.setStrokeColor(GOLD)
    c.setLineWidth(0.7)
    c.setStrokeAlpha(0.35)
    for radius in range(30, 190, 22):
        c.circle(width - 30, height - 20, radius, fill=0, stroke=1)
    c.restoreState()
    c.setFillColor(GOLD)
    c.rect(0, height - BAND - 4, width, 4, fill=1, stroke=0)
    logo(c, MARGIN, height - 50, 26)
    c.setFillColor(colors.white)
    c.setFont("Times-Bold", 14)
    c.drawString(MARGIN + 36, height - 37, BRAND)
    c.setFillColor(MIST)
    c.setFont("Helvetica", 7.5)
    c.drawString(MARGIN + 36, height - 47, TAGLINE)
    left(c, kicker.upper(), MARGIN, height - 76, WIDTH - 90,
         "Helvetica-Bold", 8, GOLD)
    y = left(c, title, MARGIN, height - 103, WIDTH - 70,
             "Times-Bold", 25, colors.white, max_lines=2, gap=1.0)
    left(c, subtitle, MARGIN, max(y - 1, height - 140), WIDTH - 40,
         "Helvetica", 9.5, MIST)


def later_band(c, title, subtitle):
    width, height = A4
    c.setFillColor(NAVY)
    c.rect(0, height - 34, width, 34, fill=1, stroke=0)
    c.setFillColor(GOLD)
    c.rect(0, height - 36.5, width, 2.5, fill=1, stroke=0)
    logo(c, MARGIN, height - 26, 18)
    left(c, title, MARGIN + 28, height - 21, 190, "Times-Bold", 11, colors.white)
    size, lines = fit(subtitle, "Helvetica", 8, 270, 1, minimum=7)
    c.setFillColor(MIST)
    c.setFont("Helvetica", size)
    c.drawRightString(width - MARGIN, height - 20, lines[0])


def cover_page(c, kicker, title, event):
    width, height = A4
    c._is_cover = True
    c.setFillColor(NAVY)
    c.rect(0, 0, width, height, fill=1, stroke=0)
    c.saveState()
    c.setStrokeColor(GOLD)
    c.setStrokeAlpha(0.28)
    c.setLineWidth(0.8)
    for radius in range(60, 520, 34):
        c.circle(width, height, radius, fill=0, stroke=1)
    c.restoreState()
    logo(c, 60, height - 110, 46)
    c.setFillColor(colors.white)
    c.setFont("Times-Bold", 20)
    c.drawString(118, height - 87, BRAND)
    c.setFillColor(MIST)
    c.setFont("Helvetica", 9)
    c.drawString(118, height - 103, TAGLINE)
    left(c, kicker.upper(), 60, height - 290, width - 120,
         "Helvetica-Bold", 10, GOLD)
    y = left(c, title, 60, height - 340, width - 120,
             "Times-Bold", 44, colors.white, max_lines=2, gap=1.05)
    c.setFillColor(GOLD)
    c.rect(60, y + 8, 80, 4, fill=1, stroke=0)
    y = left(c, event.title, 60, y - 34, width - 120,
             "Times-Italic", 21, colors.white, max_lines=4, gap=1.25)
    left(c, period(event), 60, y - 14, width - 120, "Helvetica", 11, MIST,
         max_lines=2, gap=1.4)
    left(c, event.institution.name, 60, 70, width - 120,
         "Helvetica-Bold", 10, GOLD, max_lines=2)
    c.setFillColor(GOLD)
    c.rect(0, 0, width, 12, fill=1, stroke=0)


def build_document(story, *, title, kicker, subtitle="", cover_event=None,
                   running=""):
    """Compose un document A4 ; renvoie les octets du PDF."""
    buffer = io.BytesIO()
    document = SimpleDocTemplate(
        buffer, pagesize=A4, title=title, author=BRAND,
        leftMargin=MARGIN, rightMargin=MARGIN, topMargin=62, bottomMargin=54,
    )

    def first(c, doc):
        c._is_cover = False
        if cover_event is not None:
            cover_page(c, kicker, title, cover_event)
        else:
            first_band(c, kicker, title, subtitle)

    def later(c, doc):
        c._is_cover = False
        later_band(c, title, running or subtitle)

    if cover_event is None:
        story = [Spacer(1, BAND - 62 + 22)] + story
    document.build(
        story, onFirstPage=first, onLaterPages=later, canvasmaker=NumberedCanvas
    )
    return buffer.getvalue()


# --- Blocs reutilisables --------------------------------------------------

def table(header, rows, widths, row_padding=7):
    data = [[P(cell, "head") for cell in header]]
    data += [
        [cell if isinstance(cell, Flowable) else P(cell, "cell") for cell in row]
        for row in rows
    ]
    block = Table(data, colWidths=widths, repeatRows=1)
    block.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("LINEBELOW", (0, 0), (-1, 0), 2, GOLD),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, SOFT]),
        ("LINEBELOW", (0, 1), (-1, -1), 0.5, LINE),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), row_padding),
        ("BOTTOMPADDING", (0, 0), (-1, -1), row_padding),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
    ]))
    return block


def card(pairs, width=WIDTH):
    """Fiche « libelle / valeur »."""
    block = Table(
        [[P(label.upper(), "label"), P(value, "value")] for label, value in pairs],
        colWidths=[128, width - 128],
    )
    block.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), SOFT),
        ("LINEBEFORE", (0, 0), (0, -1), 3, GOLD),
        ("LINEBELOW", (0, 0), (-1, -2), 0.6, colors.white),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 9),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 9),
        ("LEFTPADDING", (0, 0), (-1, -1), 14),
    ]))
    return block


def stats(items):
    """Bandeau de chiffres cles."""
    number = style("number", "Times-Bold", 22, 27, NAVY, alignment=TA_CENTER)
    caption = style("caption", "Helvetica-Bold", 7.5, 11, MUTED, alignment=TA_CENTER)
    block = Table(
        [[Paragraph(escape(str(v)), number) for v, _ in items],
         [Paragraph(escape(k.upper()), caption) for _, k in items]],
        colWidths=[WIDTH / len(items)] * len(items),
    )
    block.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), SOFT),
        ("LINEABOVE", (0, 0), (-1, 0), 2.5, GOLD),
        ("LINEAFTER", (0, 0), (-2, -1), 3, colors.white),
        ("TOPPADDING", (0, 0), (-1, 0), 10),
        ("BOTTOMPADDING", (0, -1), (-1, -1), 10),
    ]))
    return block


def banner(title, meta="", color=NAVY):
    """Titre de section : bandeau colore et ligne d'informations."""
    rows = [[Paragraph(escape(str(title)), style(
        "banner", "Times-Bold", 13.5, 17, colors.white))]]
    if meta:
        rows.append([Paragraph(escape(str(meta)), style(
            "bannermeta", size=8.5, leading=12, color=MIST))])
    block = Table(rows, colWidths=[WIDTH])
    block.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), color),
        ("LINEBEFORE", (0, 0), (0, -1), 5, GOLD),
        ("LEFTPADDING", (0, 0), (-1, -1), 14),
        ("TOPPADDING", (0, 0), (-1, 0), 8),
        ("BOTTOMPADDING", (0, -1), (-1, -1), 8),
    ]))
    block.keepWithNext = True
    return block


class QrBlock(Flowable):
    """QR code avec explication a cote."""

    def __init__(self, url, title, text, size=96):
        super().__init__()
        self.url, self.title, self.text, self.size = url, title, text, size

    def wrap(self, width, height):
        self.width = width
        return width, self.size + 20

    def draw(self):
        c = self.canv
        c.setStrokeColor(LINE)
        c.setFillColor(colors.white)
        c.roundRect(0, 0, self.width, self.size + 20, 10, fill=1, stroke=1)
        c.drawImage(qr_image(self.url), 10, 10, self.size, self.size)
        x = self.size + 28
        y = left(c, self.title, x, self.size - 12, self.width - x - 14,
                 "Times-Bold", 14, NAVY)
        left(c, self.text, x, y - 4, self.width - x - 14,
             "Helvetica", 9, MUTED, max_lines=4, gap=1.45)


class Pill(Flowable):
    def __init__(self, text, color=GREEN):
        super().__init__()
        self.text, self.color = text, color

    def wrap(self, width, height):
        self.width = c_width(self.text, "Helvetica-Bold", 9) + 26
        return self.width, 20

    def draw(self):
        c = self.canv
        c.setFillColor(self.color)
        c.roundRect(0, 0, self.width, 20, 10, fill=1, stroke=0)
        c.setFillColor(colors.white)
        c.setFont("Helvetica-Bold", 9)
        c.drawCentredString(self.width / 2, 6.5, self.text)


# --- Attestations ---------------------------------------------------------

def _star(c, x, y, radius):
    from math import cos, pi, sin

    path = c.beginPath()
    for index in range(10):
        r = radius if index % 2 == 0 else radius * 0.45
        angle = pi / 2 + index * pi / 5
        point = (x + r * cos(angle), y + r * sin(angle))
        (path.moveTo if index == 0 else path.lineTo)(*point)
    path.close()
    c.drawPath(path, fill=1, stroke=0)


def _corner(c, x, y, dx, dy):
    for size, color in ((92, NAVY), (68, GOLD), (60, NAVY)):
        path = c.beginPath()
        path.moveTo(x, y)
        path.lineTo(x + dx * size, y)
        path.lineTo(x, y + dy * size)
        path.close()
        c.setFillColor(color)
        c.drawPath(path, fill=1, stroke=0)


def certificate_pdf(*, kind, name, lead, event, code, url, issued_at,
                    subject=""):
    """Attestation A4 paysage ; renvoie les octets du PDF."""
    width, height = landscape(A4)
    buffer = io.BytesIO()
    c = canvas.Canvas(buffer, pagesize=(width, height))
    c.setTitle(f"Attestation - {kind}")
    c.setAuthor(BRAND)
    middle = width / 2

    c.setFillColor(IVORY)
    c.rect(0, 0, width, height, fill=1, stroke=0)
    c.setStrokeColor(NAVY)
    c.setLineWidth(7)
    c.rect(18, 18, width - 36, height - 36, fill=0, stroke=1)
    c.setStrokeColor(GOLD)
    c.setLineWidth(1.6)
    c.rect(29, 29, width - 58, height - 58, fill=0, stroke=1)
    c.setLineWidth(0.5)
    c.rect(34, 34, width - 68, height - 68, fill=0, stroke=1)
    for x, y, dx, dy in (
        (21, 21, 1, 1), (width - 21, 21, -1, 1),
        (21, height - 21, 1, -1), (width - 21, height - 21, -1, -1),
    ):
        _corner(c, x, y, dx, dy)

    logo(c, middle - 17, height - 84, 34)
    centred(c, f"{BRAND.upper()}  ·  {TAGLINE.upper()}", middle, height - 100,
            500, "Helvetica-Bold", 8, MUTED)
    centred(c, "ATTESTATION", middle, height - 145, 600, "Times-Bold", 42, NAVY)
    centred(c, kind, middle, height - 168, 500, "Times-Italic", 17, GOLD)
    c.setStrokeColor(GOLD)
    c.setLineWidth(1)
    c.line(middle - 120, height - 184, middle - 12, height - 184)
    c.line(middle + 12, height - 184, middle + 120, height - 184)
    c.setFillColor(GOLD)
    _star(c, middle, height - 184, 6)

    centred(c, "Il est certifié que", middle, height - 210, 500,
            "Helvetica", 11.5, MUTED)
    centred(c, name, middle, height - 250, width - 200,
            "Times-BoldItalic", 34, NAVY)
    c.setStrokeColor(LINE)
    c.line(middle - 220, height - 264, middle + 220, height - 264)

    y = centred(c, lead, middle, height - 288, width - 180,
                "Helvetica", 12, INK)
    if subject:
        y = centred(c, f"« {subject} »", middle, y - 6, width - 200,
                    "Times-Italic", 15, BLUE, max_lines=2)
        y = centred(c, "lors de la manifestation", middle, y - 2, 400,
                    "Helvetica", 10, MUTED)
    y = centred(c, event.title, middle, y - 12, width - 190,
                "Times-Bold", 20, NAVY, max_lines=2, gap=1.15)
    details = " · ".join(p for p in (period(event), event.institution.name) if p)
    centred(c, details, middle, y - 2, width - 200, "Helvetica", 9.5, MUTED,
            max_lines=2, gap=1.4)

    # Date et code
    left(c, "DÉLIVRÉE LE", 128, 106, 200, "Helvetica-Bold", 7.5, MUTED)
    left(c, when(issued_at, "%d/%m/%Y"), 128, 88, 200, "Times-Bold", 15, NAVY)
    left(c, "CODE DE VÉRIFICATION", 128, 70, 200, "Helvetica-Bold", 7, MUTED)
    left(c, str(code), 128, 59, 230, "Courier", 8, INK)

    # Sceau
    c.setFillColor(GOLD)
    c.circle(middle, 87, 35, fill=1, stroke=0)
    c.setStrokeColor(IVORY)
    c.setLineWidth(1.2)
    c.circle(middle, 87, 29, fill=0, stroke=1)
    c.setFillColor(NAVY)
    _star(c, middle, 93, 12)
    centred(c, "CERTIFIÉ", middle, 70, 56, "Helvetica-Bold", 7, NAVY)

    # QR
    c.setFillColor(colors.white)
    c.setStrokeColor(GOLD)
    c.setLineWidth(1.2)
    c.roundRect(width - 222, 56, 94, 94, 7, fill=1, stroke=1)
    c.drawImage(qr_image(url), width - 217, 61, 84, 84)
    centred(c, "Scanner pour vérifier", width - 175, 46, 110,
            "Helvetica", 7.5, MUTED)

    c.showPage()
    c.save()
    return buffer.getvalue()


# --- Badge ----------------------------------------------------------------

BADGE_COLORS = {"STUDENT": BLUE, "GUEST": ORANGE}


def badge_pdf(registration, url):
    """Badge A6 : nom, categorie et QR de verification."""
    width, height = 297, 420
    event = registration.event
    buffer = io.BytesIO()
    c = canvas.Canvas(buffer, pagesize=(width, height))
    c.setTitle("Badge")
    c.setAuthor(BRAND)
    middle = width / 2

    c.setFillColor(colors.white)
    c.rect(0, 0, width, height, fill=1, stroke=0)
    c.setFillColor(NAVY)
    c.rect(0, height - 150, width, 150, fill=1, stroke=0)
    c.saveState()
    clip = c.beginPath()
    clip.rect(0, height - 150, width, 150)
    c.clipPath(clip, stroke=0, fill=0)
    c.setStrokeColor(GOLD)
    c.setStrokeAlpha(0.35)
    for radius in range(25, 150, 18):
        c.circle(width, height, radius, fill=0, stroke=1)
    c.restoreState()
    # Fente du cordon
    c.setFillColor(colors.white)
    c.roundRect(middle - 28, height - 22, 56, 9, 4.5, fill=1, stroke=0)
    logo(c, 18, height - 58, 24)
    left(c, BRAND, 50, height - 49, 120, "Times-Bold", 13, colors.white)
    y = centred(c, event.title, middle, height - 82, width - 36,
                "Times-Bold", 16, colors.white, max_lines=3, gap=1.15)
    centred(c, period(event), middle, max(y - 4, height - 140), width - 28,
            "Helvetica", 7.5, MIST)
    c.setFillColor(GOLD)
    c.rect(0, height - 155, width, 5, fill=1, stroke=0)

    y = centred(c, registration.full_name, middle, height - 188, width - 32,
                "Times-Bold", 24, NAVY, max_lines=2, gap=1.05)
    centred(c, registration.email, middle, y + 1, width - 32,
            "Helvetica", 9, MUTED)

    category = registration.category
    role = category.get_name_display().upper()
    pill = min(c_width(role, "Helvetica-Bold", 13) + 44, width - 40)
    c.setFillColor(BADGE_COLORS.get(category.name, GREEN))
    c.roundRect(middle - pill / 2, 148, pill, 28, 14, fill=1, stroke=0)
    centred(c, role, middle, 157, pill - 20, "Helvetica-Bold", 13, colors.white)

    c.setStrokeColor(LINE)
    c.setFillColor(colors.white)
    c.roundRect(middle - 54, 34, 108, 104, 8, fill=1, stroke=1)
    c.drawImage(qr_image(url), middle - 48, 38, 96, 96)
    c.setFillColor(NAVY)
    c.rect(0, 0, width, 26, fill=1, stroke=0)
    centred(c, "Scanner le QR code pour vérifier l'inscription", middle, 10,
            width - 30, "Helvetica", 7.5, colors.white)
    c.showPage()
    c.save()
    return buffer.getvalue()

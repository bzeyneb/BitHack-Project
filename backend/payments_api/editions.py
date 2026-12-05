"""M6 - Editions : liste des participants, feuille d'emargement, livre des resumes.

Acces reserve (session Django, comme la consultation des inscrits) :
- l'organisateur de l'evenement (groupes A2 ou N4) ;
- les roles N1, N2, N3 en lecture seule.
"""

import csv
import io
from xml.sax.saxutils import escape

from django.http import HttpResponse, JsonResponse
from django.utils import timezone
from django.views.decorators.http import require_GET
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from documents.models import Attendance
from events.models import Event
from registrations.models import Registration
from submissions.models import Submission

from .models import RegistrationInfo
from .places import inscriptions_actives
from .views import _cellule_csv, limiter

VERT = colors.HexColor("#1a6103")
MARINE = colors.HexColor("#1f3a5f")
GRIS = colors.HexColor("#6b7280")
TRAIT = colors.HexColor("#c9ced6")
FOND = colors.HexColor("#f1f5f9")

STATUTS_PAIEMENT = {
    Registration.PaymentStatus.PAID: "Payé",
    Registration.PaymentStatus.PENDING: "En attente",
    Registration.PaymentStatus.FAILED: "Échoué",
}


# ---------------------------------------------------------------
# Acces
# ---------------------------------------------------------------
def _acces_edition(request, event_id):
    """Retourne (evenement, None) ou (None, reponse d'erreur)."""
    user = request.user
    if not user.is_authenticated or not user.is_active:
        return None, JsonResponse({"error": "Authentification requise"}, status=401)

    roles = set(user.groups.values_list("name", flat=True))
    if not roles & {"A2", "N4", "N1", "N2", "N3"}:
        return None, JsonResponse({"error": "Acces refuse"}, status=403)

    evenement = Event.objects.filter(pk=event_id).first()
    if evenement is None:
        return None, JsonResponse({"error": "Evenement introuvable"}, status=404)

    if not roles & {"N1", "N2", "N3"} and evenement.organizer_id != user.id:
        return None, JsonResponse(
            {"error": "Vous n'etes pas l'organisateur de cet evenement"}, status=403
        )
    return evenement, None


# ---------------------------------------------------------------
# Donnees
# ---------------------------------------------------------------
def _participants(event_id):
    regs = (
        inscriptions_actives(event_id)
        .select_related("category", "info")
        .order_by("category__name", "full_name")
    )
    presents = set(
        Attendance.objects.filter(registration__event_id=event_id).values_list(
            "registration_id", flat=True
        )
    )
    lignes = []
    for r in regs:
        info = getattr(r, "info", None)
        en_ligne = info is not None and info.mode == RegistrationInfo.Mode.ONLINE
        lignes.append(
            {
                "categorie": r.category.get_name_display(),
                "nom": r.full_name,
                "email": r.email,
                "mode": "En ligne" if en_ligne else "Présentiel",
                "en_ligne": en_ligne,
                "paiement": STATUTS_PAIEMENT.get(r.payment_status, r.payment_status),
                "paye": r.payment_status == Registration.PaymentStatus.PAID,
                "present": r.pk in presents,
            }
        )
    return lignes


def _communications_retenues(event_id):
    """Communications acceptees dont au moins un auteur est inscrit et a paye (RG-08)."""
    emails_payes = {
        e.lower()
        for e in Registration.objects.filter(
            event_id=event_id, payment_status=Registration.PaymentStatus.PAID
        ).values_list("email", flat=True)
    }
    qs = (
        Submission.objects.filter(
            event_id=event_id, decision=Submission.Decision.ACCEPTED
        )
        .select_related("theme")
        .prefetch_related("authors__institution")
        .order_by("theme__name", "title")
    )
    # Champ ajoute par le workflow V2 : une communication retiree n'y figure pas
    if "is_withdrawn" in {f.name for f in Submission._meta.get_fields()}:
        qs = qs.filter(is_withdrawn=False)

    retenues = []
    for s in qs:
        auteurs = list(s.authors.all())
        if any(a.email.lower() in emails_payes for a in auteurs):
            retenues.append((s, auteurs))
    return retenues


# ---------------------------------------------------------------
# Mise en page commune
# ---------------------------------------------------------------
def _styles():
    base = getSampleStyleSheet()
    return {
        "titre": ParagraphStyle(
            "titre", parent=base["Title"], fontName="Helvetica-Bold",
            fontSize=26, leading=30, textColor=MARINE, alignment=TA_CENTER,
        ),
        "sous": ParagraphStyle(
            "sous", parent=base["Normal"], fontName="Helvetica", fontSize=13,
            leading=18, textColor=GRIS, alignment=TA_CENTER,
        ),
        "h1": ParagraphStyle(
            "h1", parent=base["Heading1"], fontName="Helvetica-Bold",
            fontSize=15, leading=19, textColor=VERT, spaceBefore=14, spaceAfter=6,
            keepWithNext=1,
        ),
        "h2": ParagraphStyle(
            "h2", parent=base["Heading2"], fontName="Helvetica-Bold",
            fontSize=12, leading=15, textColor=MARINE, spaceBefore=10, spaceAfter=2,
            keepWithNext=1,
        ),
        "texte": ParagraphStyle(
            "texte", parent=base["Normal"], fontName="Helvetica",
            fontSize=10, leading=14, alignment=TA_JUSTIFY,
        ),
        "petit": ParagraphStyle(
            "petit", parent=base["Normal"], fontName="Helvetica",
            fontSize=9, leading=12, textColor=GRIS,
        ),
        "cellule": ParagraphStyle(
            "cellule", parent=base["Normal"], fontName="Helvetica",
            fontSize=9.5, leading=12,
        ),
    }


def _pied(titre_document, evenement):
    def dessiner(c, doc):
        largeur, _ = A4
        c.saveState()
        c.setStrokeColor(TRAIT)
        c.line(2 * cm, 1.6 * cm, largeur - 2 * cm, 1.6 * cm)
        c.setFont("Helvetica", 8)
        c.setFillColor(GRIS)
        c.drawString(2 * cm, 1.1 * cm, f"{titre_document} - {evenement.title}"[:90])
        c.drawRightString(largeur - 2 * cm, 1.1 * cm, f"Page {doc.page}")
        c.restoreState()

    return dessiner


def _reponse_pdf(buffer, nom_fichier):
    reponse = HttpResponse(buffer.getvalue(), content_type="application/pdf")
    reponse["Content-Disposition"] = f'attachment; filename="{nom_fichier}"'
    return reponse


def _dates(evenement):
    if evenement.start_date and evenement.end_date:
        return (
            f"Du {evenement.start_date:%d/%m/%Y} au {evenement.end_date:%d/%m/%Y}"
        )
    return ""


def _en_tete(styles, titre, evenement):
    elements = [
        Paragraph(escape(titre.upper()), styles["h1"]),
        Paragraph(escape(evenement.title), styles["h2"]),
    ]
    details = " - ".join(
        x for x in (evenement.location, _dates(evenement)) if x
    )
    if details:
        elements.append(Paragraph(escape(details), styles["petit"]))
    elements.append(
        Paragraph(f"Édité le {timezone.localtime():%d/%m/%Y à %H:%M}", styles["petit"])
    )
    elements.append(Spacer(1, 10))
    return elements


def _tableau(donnees, largeurs):
    t = Table(donnees, colWidths=largeurs, repeatRows=1)
    t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), MARINE),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, 0), 9),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, FOND]),
                ("LINEBELOW", (0, 0), (-1, -1), 0.4, TRAIT),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    return t


def _par_categorie(lignes):
    groupes = {}
    for ligne in lignes:
        groupes.setdefault(ligne["categorie"], []).append(ligne)
    return groupes


# ---------------------------------------------------------------
# Resume des editions disponibles
# ---------------------------------------------------------------
@require_GET
def editions_resume(request, event_id):
    evenement, erreur = _acces_edition(request, event_id)
    if erreur:
        return erreur
    lignes = _participants(event_id)
    return JsonResponse(
        {
            "event": evenement.title,
            "participants": len(lignes),
            "paid": sum(1 for x in lignes if x["paye"]),
            "present": sum(1 for x in lignes if x["present"]),
            "communications": len(_communications_retenues(event_id)),
        }
    )


# ---------------------------------------------------------------
# D-04 : liste des participants par categorie (PDF et CSV)
# ---------------------------------------------------------------
@require_GET
@limiter("editions", 60, 600)
def participants_pdf(request, event_id):
    evenement, erreur = _acces_edition(request, event_id)
    if erreur:
        return erreur

    lignes = _participants(event_id)
    styles = _styles()
    elements = _en_tete(styles, "Liste des participants", evenement)

    if not lignes:
        elements.append(Paragraph("Aucun participant inscrit.", styles["texte"]))
    for categorie, groupe in _par_categorie(lignes).items():
        elements.append(
            Paragraph(f"{escape(categorie)} ({len(groupe)})", styles["h1"])
        )
        donnees = [["Nom", "Mode", "Paiement", "Présence"]]
        for x in groupe:
            donnees.append(
                [
                    Paragraph(escape(x["nom"]), styles["cellule"]),
                    x["mode"],
                    x["paiement"],
                    "Présent" if x["present"] else "Absent",
                ]
            )
        elements.append(
            _tableau(donnees, [8 * cm, 3 * cm, 3 * cm, 3 * cm])
        )

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer, pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm,
        topMargin=2 * cm, bottomMargin=2.2 * cm,
        title=f"Liste des participants - {evenement.title}",
    )
    pied = _pied("Liste des participants", evenement)
    doc.build(elements, onFirstPage=pied, onLaterPages=pied)
    return _reponse_pdf(buffer, f"participants-evenement-{event_id}.pdf")


@require_GET
@limiter("editions", 60, 600)
def participants_csv(request, event_id):
    evenement, erreur = _acces_edition(request, event_id)
    if erreur:
        return erreur

    reponse = HttpResponse(content_type="text/csv; charset=utf-8")
    reponse["Content-Disposition"] = (
        f'attachment; filename="participants-evenement-{event_id}.csv"'
    )
    reponse.write("﻿")  # accents corrects dans Excel
    ecrivain = csv.writer(reponse, delimiter=";")
    ecrivain.writerow(["Catégorie", "Nom", "Email", "Mode", "Paiement", "Présence"])
    for x in _participants(event_id):
        ecrivain.writerow(
            [
                _cellule_csv(x["categorie"]),
                _cellule_csv(x["nom"]),
                _cellule_csv(x["email"]),
                x["mode"],
                x["paiement"],
                "Présent" if x["present"] else "Absent",
            ]
        )
    return reponse


# ---------------------------------------------------------------
# D-04 : feuille d'emargement (participants payes, presentiel)
# ---------------------------------------------------------------
@require_GET
@limiter("editions", 60, 600)
def emargement_pdf(request, event_id):
    evenement, erreur = _acces_edition(request, event_id)
    if erreur:
        return erreur

    lignes = [x for x in _participants(event_id) if x["paye"] and not x["en_ligne"]]
    styles = _styles()
    elements = _en_tete(styles, "Feuille d'émargement", evenement)
    elements.append(
        Paragraph(
            "Participants en présentiel dont l'inscription est payée. "
            "Les participants en ligne sont pointés par leur connexion.",
            styles["petit"],
        )
    )

    if not lignes:
        elements.append(Spacer(1, 8))
        elements.append(Paragraph("Aucun participant à émarger.", styles["texte"]))
    for categorie, groupe in _par_categorie(lignes).items():
        elements.append(
            Paragraph(f"{escape(categorie)} ({len(groupe)})", styles["h1"])
        )
        donnees = [["N°", "Nom", "Signature"]]
        for i, x in enumerate(groupe, start=1):
            donnees.append([str(i), Paragraph(escape(x["nom"]), styles["cellule"]), ""])
        t = _tableau(donnees, [1.2 * cm, 7.8 * cm, 8 * cm])
        t.setStyle(
            TableStyle(
                [
                    ("TOPPADDING", (0, 1), (-1, -1), 12),
                    ("BOTTOMPADDING", (0, 1), (-1, -1), 12),
                    ("GRID", (2, 1), (2, -1), 0.4, TRAIT),
                ]
            )
        )
        elements.append(t)

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer, pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm,
        topMargin=2 * cm, bottomMargin=2.2 * cm,
        title=f"Feuille d'emargement - {evenement.title}",
    )
    pied = _pied("Feuille d'émargement", evenement)
    doc.build(elements, onFirstPage=pied, onLaterPages=pied)
    return _reponse_pdf(buffer, f"emargement-evenement-{event_id}.pdf")


# ---------------------------------------------------------------
# D-02 : livre des resumes
# ---------------------------------------------------------------
@require_GET
@limiter("editions", 60, 600)
def livre_resumes_pdf(request, event_id):
    evenement, erreur = _acces_edition(request, event_id)
    if erreur:
        return erreur

    retenues = _communications_retenues(event_id)
    if not retenues:
        return JsonResponse(
            {"error": "Aucune communication retenue pour cet evenement"}, status=404
        )

    styles = _styles()
    elements = [
        Spacer(1, 6 * cm),
        Paragraph("LIVRE DES RÉSUMÉS", styles["titre"]),
        Spacer(1, 18),
        Paragraph(escape(evenement.title), styles["sous"]),
    ]
    if evenement.location:
        elements.append(Paragraph(escape(evenement.location), styles["sous"]))
    if _dates(evenement):
        elements.append(Paragraph(escape(_dates(evenement)), styles["sous"]))
    elements.append(PageBreak())

    # Regroupement par theme
    themes = {}
    for s, auteurs in retenues:
        themes.setdefault(s.theme.name, []).append((s, auteurs))

    # Sommaire
    elements.append(Paragraph("SOMMAIRE", styles["h1"]))
    numero = 0
    for theme, items in themes.items():
        elements.append(Paragraph(escape(theme), styles["h2"]))
        for s, auteurs in items:
            numero += 1
            noms = ", ".join(a.full_name for a in auteurs)
            elements.append(
                Paragraph(
                    f"{numero}. {escape(s.title)} <font color='#6b7280'>- {escape(noms)}</font>",
                    styles["texte"],
                )
            )
    elements.append(PageBreak())

    # Resumes
    numero = 0
    for theme, items in themes.items():
        elements.append(Paragraph(escape(theme), styles["h1"]))
        for s, auteurs in items:
            numero += 1
            elements.append(Paragraph(f"{numero}. {escape(s.title)}", styles["h2"]))
            # RG-12 : seuls les noms et affiliations des auteurs sont publies
            auteurs_txt = "; ".join(
                f"{escape(a.full_name)} ({escape(a.institution.name)})" for a in auteurs
            )
            elements.append(Paragraph(auteurs_txt, styles["petit"]))
            format_retenu = getattr(s, "accepted_format", None)
            if format_retenu:
                libelle = (
                    "Communication orale" if format_retenu == "ORAL" else "Poster"
                )
                elements.append(Paragraph(libelle, styles["petit"]))
            elements.append(Spacer(1, 4))
            elements.append(
                Paragraph(escape(s.abstract).replace("\n", "<br/>"), styles["texte"])
            )
            if s.keywords:
                elements.append(Spacer(1, 3))
                elements.append(
                    Paragraph(
                        f"<b>Mots-clés :</b> {escape(s.keywords)}", styles["petit"]
                    )
                )
            elements.append(Spacer(1, 8))

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer, pagesize=A4, leftMargin=2.2 * cm, rightMargin=2.2 * cm,
        topMargin=2 * cm, bottomMargin=2.2 * cm,
        title=f"Livre des resumes - {evenement.title}",
    )
    pied = _pied("Livre des résumés", evenement)
    doc.build(elements, onFirstPage=lambda c, d: None, onLaterPages=pied)
    return _reponse_pdf(buffer, f"livre-resumes-evenement-{event_id}.pdf")

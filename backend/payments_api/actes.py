"""D-05 (bonus) : livre d'actes, archivage BIB et indexation ASJP (API simulees)."""

import hashlib
import io
import json
import secrets
from xml.sax.saxutils import escape

from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_GET
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import cm
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer

from .editions import (
    _acces_edition,
    _communications_retenues,
    _dates,
    _pied,
    _reponse_pdf,
    _styles,
)
from .models import ArchiveDeposit
from .views import limiter


# ---------------------------------------------------------------
# Livre d'actes (versions finales des communications retenues)
# ---------------------------------------------------------------
def _construire_actes(evenement, retenues):
    styles = _styles()
    elements = [
        Spacer(1, 6 * cm),
        Paragraph("LIVRE D'ACTES", styles["titre"]),
        Spacer(1, 18),
        Paragraph(escape(evenement.title), styles["sous"]),
    ]
    if evenement.location:
        elements.append(Paragraph(escape(evenement.location), styles["sous"]))
    if _dates(evenement):
        elements.append(Paragraph(escape(_dates(evenement)), styles["sous"]))
    elements.append(Spacer(1, 12))
    elements.append(
        Paragraph(
            f"{len(retenues)} communication(s) - versions finales", styles["sous"])
    )
    elements.append(PageBreak())

    themes = {}
    for s, auteurs in retenues:
        themes.setdefault(s.theme.name, []).append((s, auteurs))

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

    numero = 0
    for theme, items in themes.items():
        elements.append(Paragraph(escape(theme), styles["h1"]))
        for s, auteurs in items:
            numero += 1
            elements.append(
                Paragraph(f"{numero}. {escape(s.title)}", styles["h2"]))
            # RG-12 : seuls les noms et affiliations des auteurs sont publies
            auteurs_txt = "; ".join(
                f"{escape(a.full_name)} ({escape(a.institution.name)})" for a in auteurs
            )
            elements.append(Paragraph(auteurs_txt, styles["petit"]))
            elements.append(
                Paragraph(
                    f"Version finale {s.version} - Réf. {str(s.reference)[:8].upper()}",
                    styles["petit"],
                )
            )
            elements.append(Spacer(1, 4))
            elements.append(
                Paragraph(escape(s.abstract).replace(
                    "\n", "<br/>"), styles["texte"])
            )
            if s.keywords:
                elements.append(Spacer(1, 3))
                elements.append(
                    Paragraph(
                        f"<b>Mots-clés :</b> {escape(s.keywords)}", styles["petit"])
                )
            elements.append(Spacer(1, 8))

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer, pagesize=A4, leftMargin=2.2 * cm, rightMargin=2.2 * cm,
        topMargin=2 * cm, bottomMargin=2.2 * cm,
        title=f"Livre d'actes - {evenement.title}",
    )
    pied = _pied("Livre d'actes", evenement)
    doc.build(elements, onFirstPage=lambda c, d: None, onLaterPages=pied)
    return buffer


@require_GET
@limiter("editions", 60, 600)
def livre_actes_pdf(request, event_id):
    evenement, erreur = _acces_edition(request, event_id)
    if erreur:
        return erreur
    retenues = _communications_retenues(event_id)
    if not retenues:
        return JsonResponse(
            {"error": "Aucune communication retenue pour cet evenement"}, status=404
        )
    return _reponse_pdf(
        _construire_actes(
            evenement, retenues), f"livre-actes-evenement-{event_id}.pdf"
    )


# ---------------------------------------------------------------
# Archivage BIB et indexation ASJP (simulation)
# ---------------------------------------------------------------
def _depot_json(d):
    return {
        "target": d.target,
        "label": d.get_target_display(),
        "reference": d.reference,
        "doi": d.doi,
        "checksum": d.checksum,
        "items": d.items,
        "deposited_at": d.deposited_at.isoformat(),
        "simulated": True,
    }


@ensure_csrf_cookie  # la page lit ce cookie pour envoyer le jeton CSRF avec le POST
@limiter("depots", 60, 600)
def depots(request, event_id):
    """GET : depots effectues ; POST {"target": "BIB" | "ASJP"} : deposer (organisateur)."""
    evenement, erreur = _acces_edition(request, event_id)
    if erreur:
        return erreur

    if request.method == "GET":
        return JsonResponse(
            {
                "communications": len(_communications_retenues(event_id)),
                "deposits": [
                    _depot_json(d) for d in ArchiveDeposit.objects.filter(event=evenement)
                ],
            }
        )

    if request.method != "POST":
        return JsonResponse({"error": "Methode non autorisee"}, status=405)

    # Seul l'organisateur depose : N1 a N3 consultent en lecture seule
    if evenement.organizer_id != request.user.id:
        return JsonResponse(
            {"error": "Seul l'organisateur de l'evenement peut deposer les actes"},
            status=403,
        )
    try:
        body = json.loads(request.body or b"{}")
    except json.JSONDecodeError:
        return JsonResponse({"error": "JSON invalide"}, status=400)
    cible = body.get("target")
    if cible not in ArchiveDeposit.Target.values:
        return JsonResponse({"error": "Cible invalide"}, status=400)

    existant = ArchiveDeposit.objects.filter(
        event=evenement, target=cible).first()
    if existant:  # idempotent : un depot deja fait est simplement renvoye
        return JsonResponse(_depot_json(existant))

    retenues = _communications_retenues(event_id)
    if not retenues:
        return JsonResponse(
            {"error": "Aucune communication retenue : rien a deposer"}, status=409
        )
    if cible == ArchiveDeposit.Target.ASJP and not ArchiveDeposit.objects.filter(
        event=evenement, target=ArchiveDeposit.Target.BIB
    ).exists():
        return JsonResponse(
            {"error": "L'archivage BIB doit preceder l'envoi a l'ASJP"}, status=409
        )

    contenu = _construire_actes(evenement, retenues).getvalue()
    suffixe = secrets.token_hex(3).upper()
    if cible == ArchiveDeposit.Target.BIB:
        reference = f"BIB-{timezone.now():%Y}-{event_id:04d}-{suffixe}"
        doi = ""
    else:
        reference = f"ASJP-{timezone.now():%Y}-{event_id:04d}-{suffixe}"
        # prefixe fictif
        doi = f"10.99999/sciencehub.{event_id}.{suffixe.lower()}"

    depot = ArchiveDeposit.objects.create(
        event=evenement,
        target=cible,
        reference=reference,
        doi=doi,
        checksum=hashlib.sha256(contenu).hexdigest(),
        items=len(retenues),
        deposited_by=request.user,
    )
    return JsonResponse(_depot_json(depot), status=201)

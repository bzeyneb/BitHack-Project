"""M6 - Attestations d'evaluateur, de comite d'organisation et de benevolat (RG-11).

- evaluateur : membre du comite scientifique dont toutes les evaluations sont rendues ;
- comite d'organisation / benevole : membre declare par l'organisateur (administration).

Chaque attestation porte un QR code qui renvoie vers une page publique de verification.
"""

import io
import os
from pathlib import Path

import qrcode
from django.http import HttpResponse, JsonResponse
from django.views.decorators.http import require_GET
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas

from documents.models import Attendance
from events.models import CommitteeMember
from registrations.models import Registration
from submissions.models import ReviewAssignment

from .attestation_fond import couleurs_attestation, fond_attestation
from .editions import _acces_edition, _communications_retenues
from .models import Attestation, OrganizationMember
from .views import limiter

MARINE = colors.HexColor("#1f3a5f")
BLEU = colors.HexColor("#3b6ea5")

TITRES = {
    Attestation.Kind.EVALUATOR: "ATTESTATION D'ÉVALUATION",
    Attestation.Kind.ORGANIZER: "ATTESTATION DE MEMBRE DU COMITÉ D'ORGANISATION",
    Attestation.Kind.VOLUNTEER: "ATTESTATION DE BÉNÉVOLAT",
    Attestation.Kind.PRESENTER: "ATTESTATION DE COMMUNICATION",
}


# ---------------------------------------------------------------
# Personnes eligibles
# ---------------------------------------------------------------
def _nom_utilisateur(user):
    return (user.get_full_name() or "").strip() or user.get_username()


def _evaluateurs_eligibles(event_id):
    """Membres du comite dont toutes les evaluations (au moins une) sont rendues."""
    resultats = []
    membres = CommitteeMember.objects.filter(event_id=event_id).select_related(
        "user", "affiliation"
    )
    for m in membres:
        affectations = ReviewAssignment.objects.filter(reviewer=m).exclude(
            status="CONFLICT"
        )
        total = affectations.count()
        if total and not affectations.exclude(status="COMPLETED").exists():
            resultats.append(
                {
                    "kind": Attestation.Kind.EVALUATOR,
                    "ref_id": m.pk,
                    "name": _nom_utilisateur(m.user),
                    "role": f"Évaluateur ({total} évaluation{'s' if total > 1 else ''})",
                    "detail": m.affiliation.name,
                    "evaluations": total,
                }
            )
    return resultats


def _membres_organisation(event_id):
    resultats = []
    for m in OrganizationMember.objects.filter(event_id=event_id):
        est_benevole = m.role == OrganizationMember.Role.VOLUNTEER
        resultats.append(
            {
                "kind": (
                    Attestation.Kind.VOLUNTEER if est_benevole
                    else Attestation.Kind.ORGANIZER
                ),
                "ref_id": m.pk,
                "name": m.full_name,
                "role": m.get_role_display(),
                "detail": "",
            }
        )
    return resultats


def _communicants(event_id):
    """Auteurs d'une communication acceptee, inscrits, ayant paye et pointes presents."""
    pointes = Attendance.objects.filter(registration__event_id=event_id).values_list(
        "registration_id", flat=True
    )
    presents = {
        e.lower()
        for e in Registration.objects.filter(
            pk__in=pointes, payment_status=Registration.PaymentStatus.PAID
        ).values_list("email", flat=True)
    }
    resultats = []
    for soumission, auteurs in _communications_retenues(event_id):
        for a in auteurs:
            if a.email.lower() in presents:
                resultats.append(
                    {
                        "kind": Attestation.Kind.PRESENTER,
                        "ref_id": a.pk,
                        "name": a.full_name,
                        "role": soumission.title[:100],
                        "detail": soumission.title,
                    }
                )
    return resultats


def _eligibles(event_id):
    return (
        _evaluateurs_eligibles(event_id)
        + _membres_organisation(event_id)
        + _communicants(event_id)
    )


# ---------------------------------------------------------------
# Liste (organisateur)
# ---------------------------------------------------------------
@require_GET
def attestations_liste(request, event_id):
    evenement, erreur = _acces_edition(request, event_id)
    if erreur:
        return erreur
    delivrees = {
        (a.kind, a.ref_id): a
        for a in Attestation.objects.filter(event_id=event_id)
    }
    items = []
    for p in _eligibles(event_id):
        att = delivrees.get((p["kind"], p["ref_id"]))
        items.append(
            {
                "kind": p["kind"],
                "ref_id": p["ref_id"],
                "name": p["name"],
                "role": p["role"],
                "revoked": bool(att and att.is_revoked),
            }
        )
    return JsonResponse({"event": evenement.title, "attestations": items})


# ---------------------------------------------------------------
# PDF
# ---------------------------------------------------------------
def _taille_nom(c, texte, largeur_max, taille_max=30, taille_min=16):
    taille = taille_max
    while taille > taille_min and c.stringWidth(texte, "Helvetica-Bold", taille) > largeur_max:
        taille -= 1
    return taille


def _dessiner(attestation, personne, evenement):
    frontend = os.environ.get("FRONTEND_URL", "http://localhost:5173")
    url = f"{frontend}/verifier-attestation/{attestation.code}"
    qr = qrcode.make(url, border=1)
    qr_buffer = io.BytesIO()
    qr.save(qr_buffer, format="PNG")
    qr_buffer.seek(0)

    W, H = A4[1], A4[0]  # A4 paysage
    buffer = io.BytesIO()
    c = canvas.Canvas(buffer, pagesize=(W, H))

    kind = attestation.kind
    _, principal, secondaire = couleurs_attestation(kind)

    # fond blanc, cadre de la couleur du type d'attestation
    c.drawImage(ImageReader(fond_attestation(kind)), 0, 0, width=W, height=H)

    titre = TITRES[kind]
    c.setFillColor(principal)
    taille_titre = 34 if len(titre) < 32 else 22
    c.setFont("Helvetica-Bold", taille_titre)
    c.drawCentredString(W / 2, H - 140, titre)

    c.setFillColor(secondaire)
    c.setFont("Helvetica", 14)
    c.drawCentredString(W / 2, H - 190, "Il est certifié que")

    nom = attestation.holder_name
    c.setFillColor(principal)
    c.setFont("Helvetica-Bold", _taille_nom(c, nom, W - 300))
    c.drawCentredString(W / 2, H - 245, nom)

    c.setFillColor(secondaire)
    c.setFont("Helvetica", 14)
    y_evenement = H - 330
    if kind == Attestation.Kind.EVALUATOR:
        nb = personne.get("evaluations", 0)
        phrase = (
            f"a rendu {nb} évaluation{'s' if nb > 1 else ''} en qualité d'évaluateur "
            "du comité scientifique de"
        )
    elif kind == Attestation.Kind.PRESENTER:
        phrase = "a présenté la communication"
    elif kind == Attestation.Kind.VOLUNTEER:
        phrase = "a participé en qualité de bénévole à l'organisation de"
    else:
        phrase = (
            f"a été membre du comité d'organisation ({attestation.role_label.lower()}) de"
        )
    c.drawCentredString(W / 2, H - 290, phrase)

    if kind == Attestation.Kind.PRESENTER:
        c.setFillColor(principal)
        c.setFont("Helvetica-Bold", 15)
        c.drawCentredString(
            W / 2, H - 316, f"« {attestation.role_label[:85]} »")
        c.setFillColor(secondaire)
        c.setFont("Helvetica", 14)
        c.drawCentredString(W / 2, H - 342, "lors de")
        y_evenement = H - 380

    c.setFillColor(principal)
    c.setFont("Helvetica-Bold", 22)
    c.drawCentredString(W / 2, y_evenement, evenement.title[:50])

    c.setFillColor(secondaire)
    c.setFont("Helvetica", 11)
    c.drawString(140, 80, f"Délivrée le {attestation.issued_at:%d/%m/%Y}")

    c.setFillColor(colors.white)
    c.roundRect(W - 180, 62, 100, 100, 6, fill=1, stroke=0)
    c.drawImage(ImageReader(qr_buffer), W - 175, 67, width=90, height=90)
    c.setFillColor(principal)
    c.setFont("Helvetica", 8)
    c.drawCentredString(W - 130, 50, "Vérifier l'authenticité")

    c.save()
    buffer.seek(0)
    return buffer.getvalue()


@require_GET
@limiter("attestations", 60, 600)
def attestation_pdf(request, event_id, kind, ref_id):
    evenement, erreur = _acces_edition(request, event_id)
    if erreur:
        return erreur

    personne = next(
        (p for p in _eligibles(event_id)
         if p["kind"] == kind and p["ref_id"] == ref_id),
        None,
    )
    if personne is None:
        return JsonResponse(
            {"error": "Aucune attestation ne peut etre delivree pour cette personne"},
            status=404,
        )

    attestation, _ = Attestation.objects.get_or_create(
        event=evenement,
        kind=kind,
        ref_id=ref_id,
        defaults={"holder_name": personne["name"],
                  "role_label": personne["role"]},
    )
    if attestation.is_revoked:
        return JsonResponse({"error": "Attestation revoquee"}, status=403)

    reponse = HttpResponse(_dessiner(attestation, personne, evenement),
                           content_type="application/pdf")
    reponse["Content-Disposition"] = (
        f'attachment; filename="attestation-{kind.lower()}-{ref_id}.pdf"'
    )
    return reponse


# ---------------------------------------------------------------
# Verification publique (QR code)
# ---------------------------------------------------------------
@require_GET
@limiter("verification-attestation", 120, 600)
def attestation_verify(request, code):
    att = Attestation.objects.select_related("event").filter(code=code).first()
    if att is None:
        return JsonResponse({"valid": False}, status=404)
    return JsonResponse(
        {
            "valid": not att.is_revoked,
            "kind": att.kind,
            "kind_label": att.get_kind_display(),
            "full_name": att.holder_name,
            "role": att.role_label,
            "event": att.event.title,
            "issued_at": att.issued_at.isoformat(),
        }
    )

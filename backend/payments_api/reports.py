"""D-05 (bonus) : rapport final (bilans participatif, financier, scientifique) et archive."""

import hashlib
import io
import json
import zipfile
from decimal import Decimal

from django.db.models import Sum
from django.http import HttpResponse
from django.utils import timezone
from django.views.decorators.http import require_GET
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import cm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

from registrations.models import Payment
from submissions.models import Submission

from . import actes, editions
from .editions import (
    _acces_edition,
    _communications_retenues,
    _en_tete,
    _participants,
    _pied,
    _reponse_pdf,
    _styles,
    _tableau,
)
from .models import Cancellation, Lodging, LodgingBooking, WaitingEntry
from .places import inscriptions_actives
from .views import limiter


def _da(montant):
    montant = Decimal(montant or 0)
    return f"{montant:,.2f}".replace(",", " ") + " DA"


def _pourcent(partie, total):
    return f"{(100 * partie / total):.0f} %" if total else "-"


def _bilans(evenement):
    event_id = evenement.pk
    lignes = _participants(event_id)
    actives = inscriptions_actives(event_id)

    par_categorie = {}
    for x in lignes:
        c = par_categorie.setdefault(x["categorie"], [0, 0, 0])
        c[0] += 1
        c[1] += 1 if x["paye"] else 0
        c[2] += 1 if x["present"] else 0

    recettes = Payment.objects.filter(
        registration__in=actives, status=Payment.Status.SUCCESS
    ).aggregate(t=Sum("amount"))["t"] or Decimal(0)
    annulations = Cancellation.objects.filter(registration__event_id=event_id)
    remboursements = sum(
        (a.refund_amount for a in annulations if a.was_paid), Decimal(0))

    soumissions = Submission.objects.filter(event_id=event_id)
    par_decision = {}
    for s in soumissions:
        par_decision[s.get_decision_display()] = par_decision.get(
            s.get_decision_display(), 0) + 1

    places = sum(h.places for h in Lodging.objects.filter(event_id=event_id))
    reservees = LodgingBooking.objects.filter(
        lodging__event_id=event_id, registration__in=actives
    ).count()

    return {
        "lignes": lignes,
        "par_categorie": par_categorie,
        "recettes": recettes,
        "remboursements": remboursements,
        "annulations": annulations.count(),
        "attente": WaitingEntry.objects.filter(event_id=event_id).count(),
        "soumissions": soumissions.count(),
        "par_decision": par_decision,
        "retenues": len(_communications_retenues(event_id)),
        "hebergement": (places, reservees),
    }


def _construire_rapport(evenement):
    b = _bilans(evenement)
    styles = _styles()
    lignes = b["lignes"]
    total = len(lignes)
    payes = sum(1 for x in lignes if x["paye"])
    presents = sum(1 for x in lignes if x["present"])
    en_ligne = sum(1 for x in lignes if x["en_ligne"])

    e = _en_tete(styles, "Rapport final", evenement)

    # --- Bilan participatif ---
    e.append(Paragraph("1. Bilan participatif", styles["h1"]))
    donnees = [["Catégorie", "Inscrits", "Payés", "Présents"]]
    for nom, (n, p, pr) in b["par_categorie"].items():
        donnees.append([nom, str(n), str(p), str(pr)])
    donnees.append(["Total", str(total), str(payes), str(presents)])
    e.append(_tableau(donnees, [8 * cm, 3 * cm, 3 * cm, 3 * cm]))
    e.append(Spacer(1, 8))
    e.append(
        Paragraph(
            f"{total} inscription(s), dont {en_ligne} en ligne et {total - en_ligne} en "
            f"présentiel. Taux de paiement : {_pourcent(payes, total)}. Taux de présence "
            f"parmi les inscrits payés : {_pourcent(presents, payes)}. "
            f"{b['annulations']} annulation(s) ; {b['attente']} personne(s) passée(s) par "
            f"la liste d'attente.",
            styles["texte"],
        )
    )
    places, reservees = b["hebergement"]
    if places:
        e.append(
            Paragraph(
                f"Hébergement en résidence universitaire : {reservees} réservation(s) "
                f"pour {places} place(s).",
                styles["texte"],
            )
        )

    # --- Bilan financier ---
    e.append(Paragraph("2. Bilan financier", styles["h1"]))
    estime = Decimal(evenement.estimated_budget or 0)
    net = b["recettes"]
    donnees = [
        ["Poste", "Montant"],
        ["Budget prévisionnel", _da(estime)],
        ["Budget approuvé", _da(evenement.approved_budget)
         if evenement.approved_budget is not None else "Non défini"],
        ["Recettes d'inscription encaissées", _da(net)],
        ["Remboursements à effectuer (annulations)", _da(b["remboursements"])],
        ["Couverture du budget prévisionnel par les recettes",
            _pourcent(net, estime)],
    ]
    e.append(_tableau(donnees, [11 * cm, 6 * cm]))
    e.append(Spacer(1, 6))
    e.append(
        Paragraph(
            "Les dépenses réelles ne sont pas saisies dans la plateforme : la comparaison "
            "porte sur le budget prévisionnel et les recettes d'inscription.",
            styles["petit"],
        )
    )

    # --- Bilan scientifique ---
    e.append(Paragraph("3. Bilan scientifique", styles["h1"]))
    if b["soumissions"]:
        donnees = [["Décision", "Communications"]]
        for libelle, n in b["par_decision"].items():
            donnees.append([libelle, str(n)])
        donnees.append(["Total des soumissions", str(b["soumissions"])])
        e.append(_tableau(donnees, [11 * cm, 6 * cm]))
        e.append(Spacer(1, 8))
        e.append(
            Paragraph(
                f"{b['retenues']} communication(s) retenue(s) pour le livre des résumés "
                "(acceptées, avec un auteur inscrit et à jour de paiement).",
                styles["texte"],
            )
        )
    else:
        e.append(
            Paragraph("Aucune soumission pour cet événement.", styles["texte"]))

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer, pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm,
        topMargin=2 * cm, bottomMargin=2.2 * cm,
        title=f"Rapport final - {evenement.title}",
    )
    pied = _pied("Rapport final", evenement)
    doc.build(e, onFirstPage=pied, onLaterPages=pied)
    return buffer


@require_GET
@limiter("editions", 60, 600)
def rapport_final_pdf(request, event_id):
    evenement, erreur = _acces_edition(request, event_id)
    if erreur:
        return erreur
    return _reponse_pdf(_construire_rapport(evenement), f"rapport-final-evenement-{event_id}.pdf")


@require_GET
@limiter("archive", 20, 600)
def archive_zip(request, event_id):
    """Archive de l'evenement : documents officiels et fiche de metadonnees (D-05)."""
    evenement, erreur = _acces_edition(request, event_id)
    if erreur:
        return erreur

    fichiers = {
        "rapport-final.pdf": _construire_rapport(evenement).getvalue(),
    }
    for nom, vue in (
        ("liste-des-participants.pdf", editions.participants_pdf),
        ("liste-des-participants.csv", editions.participants_csv),
        ("feuille-emargement.pdf", editions.emargement_pdf),
        ("livre-des-resumes.pdf", editions.livre_resumes_pdf),
        ("livre-d-actes.pdf", actes.livre_actes_pdf),
    ):
        reponse = vue(request, event_id)
        if reponse.status_code == 200:
            fichiers[nom] = reponse.content

    metadonnees = {
        "evenement": evenement.title,
        "identifiant": evenement.pk,
        "archive_le": timezone.now().isoformat(),
        "inscriptions": len(_participants(event_id)),
        "communications_retenues": len(_communications_retenues(event_id)),
        "fichiers": {
            nom: hashlib.sha256(contenu).hexdigest() for nom, contenu in fichiers.items()
        },
    }
    fichiers["metadonnees.json"] = json.dumps(
        metadonnees, ensure_ascii=False, indent=2
    ).encode("utf-8")

    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as z:
        for nom, contenu in fichiers.items():
            z.writestr(nom, contenu)
    reponse = HttpResponse(buffer.getvalue(), content_type="application/zip")
    reponse["Content-Disposition"] = f'attachment; filename="archive-evenement-{event_id}.zip"'
    return reponse

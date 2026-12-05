"""Editions de cloture : livre d'actes, rapport final, archive ZIP, depots BIB/ASJP (simules)."""
import hashlib
import io
import json
import secrets
import zipfile
from decimal import Decimal

from django.db.models import Sum
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from reportlab.platypus import CondPageBreak, PageBreak, Spacer
from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from documents import pdfkit
from documents.models import Attendance
from documents.pdfkit import P
from events.models import Event
from programs import editions
from programs.services import check_program_permission
from registrations.models import Payment, Registration, WaitingEntry
from submissions.models import Submission

from .models import ArchiveDeposit, Cancellation, Lodging, LodgingBooking


def _event(request, event_id):
    event = get_object_or_404(Event, pk=event_id)
    check_program_permission(request.user, event)
    return event


def communications_retenues(event):
    """Acceptees, non retirees, avec au moins un auteur inscrit et a jour de paiement."""
    payes = {
        e.lower() for e in Registration.objects.filter(
            event=event, payment_status=Registration.PaymentStatus.PAID
        ).values_list("email", flat=True)
    }
    qs = Submission.objects.filter(
        event=event, decision=Submission.Decision.ACCEPTED, is_withdrawn=False
    ).select_related("theme").prefetch_related("authors__institution").order_by(
        "theme__name", "title")
    retenues = []
    for s in qs:
        auteurs = list(s.authors.all())
        if any(a.email.lower() in payes for a in auteurs):
            retenues.append((s, auteurs))
    return retenues


def _da(montant):
    return f"{Decimal(montant or 0):,.2f}".replace(",", " ") + " DA"


def _pct(a, b):
    return f"{100 * a / b:.0f} %" if b else "-"


# ------------------------------------------------------------------ actes
def actes_bytes(event, retenues):
    story = [pdfkit.table(
        ["Thème", "Communications"],
        [[t, str(n)] for t, n in _compte_themes(retenues)], [350, 161])]
    story += [Spacer(1, 10), P(f"{len(retenues)} communication(s) - versions finales.", "small")]
    themes = {}
    for s, auteurs in retenues:
        themes.setdefault(s.theme.name, []).append((s, auteurs))
    for theme, items in themes.items():
        story += [PageBreak(), pdfkit.banner(theme, f"{len(items)} communication(s)"),
                  Spacer(1, 14)]
        for s, auteurs in items:
            noms = "; ".join(f"{a.full_name} ({a.institution.name})" for a in auteurs)
            story += [
                CondPageBreak(130), P(s.title, "h2"), P(noms, "authors"),
                P(f"Version finale {s.version} - Réf. {str(s.reference)[:8].upper()}", "small"),
                Spacer(1, 6), P(s.abstract, "justified"), Spacer(1, 6),
                pdfkit.card([("Mots-clés", s.keywords)]), Spacer(1, 18),
            ]
    return pdfkit.build_document(
        story, title="Livre d'actes", kicker="Actes de la manifestation",
        running=event.title, cover_event=event)


def _compte_themes(retenues):
    c = {}
    for s, _ in retenues:
        c[s.theme.name] = c.get(s.theme.name, 0) + 1
    return c.items()


def _pdf(nom, contenu):
    r = HttpResponse(contenu, content_type="application/pdf")
    r["Content-Disposition"] = f'inline; filename="{nom}.pdf"'
    r["Cache-Control"] = "private, no-store"
    return r


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def livre_actes(request, event_id):
    event = _event(request, event_id)
    retenues = communications_retenues(event)
    if not retenues:
        raise ValidationError("Aucune communication retenue pour cet événement.")
    return _pdf("livre-d-actes", actes_bytes(event, retenues))


# ---------------------------------------------------------------- rapport
def rapport_bytes(event):
    regs = list(Registration.objects.filter(event=event).select_related("category"))
    annulees = set(Cancellation.objects.filter(
        registration__event=event).values_list("registration_id", flat=True))
    actives = [r for r in regs if r.pk not in annulees]
    presents = set(Attendance.objects.filter(
        registration__event=event).values_list("registration_id", flat=True))
    paid = Registration.PaymentStatus.PAID

    par_cat = {}
    for r in actives:
        nom = "Invité" if r.category.name == "GUEST" else r.category.get_name_display()
        c = par_cat.setdefault(nom, [0, 0, 0])
        c[0] += 1
        c[1] += r.payment_status == paid
        c[2] += r.pk in presents
    total = len(actives)
    payes = sum(c[1] for c in par_cat.values())
    pres = sum(c[2] for c in par_cat.values())
    en_ligne = sum(1 for r in actives if r.attendance_mode == "ONLINE")

    annulations = Cancellation.objects.filter(registration__event=event)
    rembourse = sum((a.refund_amount for a in annulations if a.was_paid), Decimal(0))
    encaisse = Payment.objects.filter(
        registration__event=event, status=Payment.Status.SUCCESS
    ).aggregate(t=Sum("amount"))["t"] or Decimal(0)
    net = encaisse - rembourse
    estime = Decimal(event.estimated_budget or 0)
    attente = WaitingEntry.objects.filter(event=event).count()

    places = sum(h.places for h in Lodging.objects.filter(event=event))
    reservees = LodgingBooking.objects.filter(lodging__event=event).count()
    if places:
        story_hebergement = (f" Hébergement en résidence universitaire : {reservees} "
                             f"réservation(s) pour {places} place(s).")
    else:
        story_hebergement = ""

    soums = Submission.objects.filter(event=event)
    decisions = {}
    for s in soums:
        decisions[s.get_decision_display()] = decisions.get(s.get_decision_display(), 0) + 1
    retenues = len(communications_retenues(event))

    story = [
        P("1. Bilan participatif", "h1"),
        pdfkit.stats([(total, "Inscrits actifs"), (payes, "Payés"), (pres, "Présents")]),
        Spacer(1, 10),
        pdfkit.table(
            ["Catégorie", "Inscrits", "Payés", "Présents"],
            [[n, str(a), str(b), str(c)] for n, (a, b, c) in par_cat.items()]
            + [["Total", str(total), str(payes), str(pres)]],
            [250, 87, 87, 87]),
        Spacer(1, 8),
        P(f"{en_ligne} inscription(s) en ligne, {total - en_ligne} en présentiel. "
          f"Taux de paiement : {_pct(payes, total)}. Taux de présence parmi les payés : "
          f"{_pct(pres, payes)}. {annulations.count()} annulation(s) ; "
          f"{attente} personne(s) en liste d'attente.{story_hebergement}", "justified"),
        Spacer(1, 18),
        P("2. Bilan financier", "h1"),
        pdfkit.table(["Poste", "Montant"], [
            ["Budget prévisionnel", _da(estime)],
            ["Budget approuvé", _da(event.approved_budget)
             if event.approved_budget is not None else "Non défini"],
            ["Recettes encaissées", _da(encaisse)],
            ["Remboursements (annulations)", _da(rembourse)],
            ["Recettes nettes", _da(net)],
            ["Couverture du budget prévisionnel", _pct(net, estime)],
        ], [350, 161]),
        Spacer(1, 6),
        P("Les dépenses réelles ne sont pas saisies dans la plateforme : la comparaison "
          "porte sur le budget prévisionnel et les recettes d'inscription.", "small"),
        Spacer(1, 18),
        P("3. Bilan scientifique", "h1"),
    ]
    if soums:
        story += [
            pdfkit.table(["Décision", "Communications"],
                         [[k, str(v)] for k, v in decisions.items()]
                         + [["Total des soumissions", str(len(soums))]], [350, 161]),
            Spacer(1, 8),
            P(f"{retenues} communication(s) retenue(s) pour le livre d'actes.", "justified"),
        ]
    else:
        story.append(P("Aucune soumission pour cet événement."))
    return pdfkit.build_document(
        story, title="Rapport final", kicker="Bilan de la manifestation",
        running=event.title, subtitle=f"{event.title} — {pdfkit.period(event)}")


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def rapport_final(request, event_id):
    return _pdf("rapport-final", rapport_bytes(_event(request, event_id)))


# ---------------------------------------------------------------- archive
@api_view(["GET"])
@permission_classes([IsAuthenticated])
def archive_zip(request, event_id):
    event = _event(request, event_id)
    fichiers = {"rapport-final.pdf": rapport_bytes(event)}
    for nom, vue in (
        ("liste-des-participants.pdf", editions.participants_pdf),
        ("feuille-emargement.pdf", editions.attendance_sheets_pdf),
    ):
        try:
            r = vue(request._request, event_id)
            if r.status_code == 200:
                fichiers[nom] = r.content
        except Exception:
            pass
    retenues = communications_retenues(event)
    if retenues:
        fichiers["livre-d-actes.pdf"] = actes_bytes(event, retenues)
    meta = {
        "evenement": event.title, "identifiant": event.pk,
        "archive_le": timezone.now().isoformat(),
        "communications_retenues": len(retenues),
        "fichiers": {n: hashlib.sha256(c).hexdigest() for n, c in fichiers.items()},
    }
    fichiers["metadonnees.json"] = json.dumps(meta, ensure_ascii=False, indent=2).encode()
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for n, c in fichiers.items():
            z.writestr(n, c)
    r = HttpResponse(buf.getvalue(), content_type="application/zip")
    r["Content-Disposition"] = f'attachment; filename="archive-evenement-{event_id}.zip"'
    return r


# ----------------------------------------------------------------- depots
def _depot(d):
    return {"target": d.target, "label": d.get_target_display(), "reference": d.reference,
            "doi": d.doi, "checksum": d.checksum, "items": d.items,
            "deposited_at": d.deposited_at.isoformat(), "simulated": True}


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
def depots(request, event_id):
    """GET : dépôts faits. POST {target: BIB|ASJP} : déposer (BIB avant ASJP, idempotent)."""
    event = _event(request, event_id)
    if request.method == "GET":
        return Response({
            "communications": len(communications_retenues(event)),
            "deposits": [_depot(d) for d in ArchiveDeposit.objects.filter(event=event)],
        })
    cible = request.data.get("target")
    if cible not in ArchiveDeposit.Target.values:
        raise ValidationError("Cible invalide.")
    existant = ArchiveDeposit.objects.filter(event=event, target=cible).first()
    if existant:
        return Response(_depot(existant))
    retenues = communications_retenues(event)
    if not retenues:
        return Response({"detail": "Aucune communication retenue : rien à déposer."}, status=409)
    if cible == ArchiveDeposit.Target.ASJP and not ArchiveDeposit.objects.filter(
            event=event, target=ArchiveDeposit.Target.BIB).exists():
        return Response({"detail": "L'archivage BIB doit précéder l'envoi à l'ASJP."}, status=409)
    suffixe = secrets.token_hex(3).upper()
    an = timezone.now().year
    if cible == ArchiveDeposit.Target.BIB:
        ref, doi = f"BIB-{an}-{event.pk:04d}-{suffixe}", ""
    else:
        ref, doi = (f"ASJP-{an}-{event.pk:04d}-{suffixe}",
                    f"10.99999/chinguett.{event.pk}.{suffixe.lower()}")
    d = ArchiveDeposit.objects.create(
        event=event, target=cible, reference=ref, doi=doi, items=len(retenues),
        checksum=hashlib.sha256(actes_bytes(event, retenues)).hexdigest(),
        deposited_by=request.user)
    return Response(_depot(d), status=201)

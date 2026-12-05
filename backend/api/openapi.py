"""Specification OpenAPI 3 de la plateforme.

Les chemins sont lus dans le routeur Django et les corps de requete dans les
serialiseurs : seules les descriptions sont ecrites ici. Un test echoue si une
route existe sans description, ou l'inverse.
"""
import re

from django.urls import URLPattern, get_resolver
from django.utils.module_loading import import_string
from rest_framework import serializers

PUBLIC, USER = [], [{"session": []}]


def op(tag, summary, auth=USER, body=None, query=(), codes=(200,), note="", media="application/json"):
    return {"tag": tag, "summary": summary, "auth": auth, "body": body,
            "query": query, "codes": codes, "note": note, "media": media}


def fields(**kinds):
    """Corps decrit a la main : nom=type, ou nom=[valeurs permises]."""
    properties, required = {}, []
    for name, kind in kinds.items():
        optional = name.endswith("_opt")
        name = name.removesuffix("_opt")
        if isinstance(kind, list):
            properties[name] = {"type": "string", "enum": kind}
        else:
            properties[name] = {"type": kind}
        if not optional:
            required.append(name)
    return {"type": "object", "properties": properties, "required": required}


E, S, P, Y = "events.", "submissions.serializers.", "programs.serializers.", "Paiement CIB simulé (SATIM)"
SIGNUP = fields(first_name="string", last_name="string", email="string", institution="string",
                country="string", password="string", consent="boolean")
REGISTER = fields(full_name="string", email="string", category_id="integer",
                  attendance_mode_opt=["ONSITE", "ONLINE"], consent="boolean",
                  diet_opt=["STANDARD", "VEGETARIAN", "GLUTEN_FREE", "DIABETIC"],
                  special_needs_opt="string")
PERIOD = ("start", "end")
PDF = "Réponse PDF."

OPERATIONS = {
    # Comptes
    "GET /api/m1/auth/csrf/": op("Comptes", "Déposer le cookie CSRF", PUBLIC),
    "POST /api/m1/auth/login/": op("Comptes", "Connexion", PUBLIC, fields(username="string", password="string"), codes=(200, 400, 401)),
    "GET /api/m1/auth/me/": op("Comptes", "Utilisateur connecté et rôles", codes=(200, 401)),
    "POST /api/m1/auth/logout/": op("Comptes", "Déconnexion"),
    "POST /api/accounts/register/": op("Comptes", "Créer un compte externe", PUBLIC, SIGNUP, codes=(201, 400, 409, 429)),
    "GET /api/m1/activation/{token}/": op("Comptes", "Détail d'une invitation externe", PUBLIC, codes=(200, 400, 404)),
    "POST /api/m1/activation/": op("Comptes", "Activer un compte invité", PUBLIC, E + "external_invitation_serializers.ExternalActivationSerializer", codes=(201, 400)),
    # M1
    "GET /api/m1/events/": op("M1 Événements", "Mes manifestations"),
    "POST /api/m1/events/": op("M1 Événements", "Créer un brouillon (EV-01)", body=E + "serializers.M1EventSerializer", codes=(201, 400, 403)),
    "GET /api/m1/events/{pk}/": op("M1 Événements", "Détail d'une manifestation", codes=(200, 404)),
    "PATCH /api/m1/events/{pk}/": op("M1 Événements", "Modifier un brouillon", body=E + "serializers.M1EventSerializer", codes=(200, 400, 404)),
    "POST /api/m1/events/{pk}/submit/": op("M1 Événements", "Soumettre à validation", codes=(200, 400), note="Refus si délai (RG-14), type hors liste ou salle occupée. Renvoie les avertissements RG-03 et RG-15."),
    "GET /api/m1/event-types/": op("M1 Événements", "Liste fixe des types et délais", PUBLIC),
    "GET /api/m1/agenda/": op("M1 Événements", "Agenda consolidé", PUBLIC, query=("faculty", "type", "from", "to"), note="Vue interne si l'utilisateur a un rôle."),
    "GET /api/m1/proposal-options/": op("M1 Événements", "Entités, formats et avertissements calendrier", query=PERIOD),
    "GET /api/m1/rooms/": op("M1 Salles", "Salles proposées et disponibilité", query=("entity",) + PERIOD),
    "GET /api/r13/rooms/": op("M1 Salles", "Mock R13 : salles", PUBLIC),
    "GET /api/r13/rooms/{room_id}/availability/": op("M1 Salles", "Mock R13 : disponibilité", PUBLIC, query=PERIOD, codes=(200, 400, 404)),
    "GET /api/m1/public/events/": op("M1 Page publique", "Manifestations publiées", PUBLIC),
    "GET /api/m1/public/events/{slug}/": op("M1 Page publique", "Page publique", PUBLIC, codes=(200, 404)),
    # Comites
    "GET /api/m1/events/{event_id}/committee/": op("M1 Comités", "Comité scientifique"),
    "POST /api/m1/events/{event_id}/committee/": op("M1 Comités", "Ajouter un membre", body=E + "committee_serializers.CommitteeMemberSerializer", codes=(201, 400, 403)),
    "GET /api/m1/events/{event_id}/committee/candidates/": op("M1 Comités", "Chercheurs disponibles", query=("search",)),
    "GET /api/m1/events/{event_id}/committee/{pk}/": op("M1 Comités", "Détail d'un membre", codes=(200, 404)),
    "PATCH /api/m1/events/{event_id}/committee/{pk}/": op("M1 Comités", "Modifier un membre en attente", body=E + "committee_serializers.CommitteeMemberSerializer", codes=(200, 400)),
    "DELETE /api/m1/events/{event_id}/committee/{pk}/": op("M1 Comités", "Retirer un membre en attente", codes=(204, 400)),
    "GET /api/m1/invitations/": op("M1 Comités", "Mes invitations"),
    "GET /api/m1/invitations/{pk}/": op("M1 Comités", "Détail d'une invitation", codes=(200, 404)),
    "POST /api/m1/invitations/{pk}/decision/": op("M1 Comités", "Accepter ou refuser", body=E + "committee_serializers.InvitationDecisionSerializer", codes=(200, 400)),
    "GET /api/m1/events/{event_id}/external-invitations/": op("M1 Comités", "Invitations externes"),
    "POST /api/m1/events/{event_id}/external-invitations/": op("M1 Comités", "Inviter un expert externe (e-mail)", body=E + "external_invitation_serializers.ExternalInvitationSerializer", codes=(201, 400)),
    "GET /api/m1/events/{event_id}/external-invitations/{pk}/": op("M1 Comités", "Détail d'une invitation externe", codes=(200, 404)),
    "GET /api/m1/organisation/events/": op("M1 Comités", "Mes manifestations organisées"),
    "GET /api/m1/events/{event_id}/organisation/": op("M1 Comités", "Comité d'organisation", codes=(200, 403)),
    "POST /api/m1/events/{event_id}/organisation/": op("M1 Comités", "Ajouter un membre", body=E + "organisation.MemberSerializer", codes=(200, 400, 403)),
    "DELETE /api/m1/events/{event_id}/organisation/{member_id}/": op("M1 Comités", "Retirer un membre", codes=(204, 403)),
    "GET /api/m1/events/{event_id}/payments/": op("M1 Comités", "Paiements (organisateur et trésorier)", codes=(200, 403)),
    # Validation
    **{f"GET /api/m1/{n}/events/": op("M1 Validation", f"Dossiers en attente {n.upper()}", codes=(200, 403)) for n in ("n1", "n2", "n3")},
    **{f"GET /api/m1/{n}/events/{{pk}}/": op("M1 Validation", f"Dossier {n.upper()}", codes=(200, 404)) for n in ("n1", "n2", "n3")},
    **{f"POST /api/m1/{n}/events/{{pk}}/decision/": op("M1 Validation", f"Décision {n.upper()} avec avis ou motif", body=E + f"serializers.{n.upper()}DecisionSerializer", codes=(200, 400, 404)) for n in ("n1", "n2", "n3")},
    # M2
    "GET /api/call-for-papers/": op("M2 Soumissions", "Appels à communications", PUBLIC),
    "GET /api/call-for-papers/{pk}/": op("M2 Soumissions", "Détail d'un appel", PUBLIC, codes=(200, 404)),
    "GET /api/m1/events/{event_id}/call/": op("M2 Soumissions", "Réglage de l'appel"),
    "PUT /api/m1/events/{event_id}/call/": op("M2 Soumissions", "Publier ou modifier l'appel, avec motif", body=E + "call.CallSerializer", codes=(200, 400, 404)),
    "GET /api/submission-institutions/": op("M2 Soumissions", "Institutions pour les auteurs"),
    "GET /api/submissions/": op("M2 Soumissions", "Mes communications"),
    "POST /api/submissions/": op("M2 Soumissions", "Soumettre une communication", body=S + "SubmissionCreateSerializer", media="multipart/form-data", codes=(201, 400), note="`authors` : tableau JSON. PDF de 10 Mo au plus, 300 mots, 3 soumissions par auteur principal."),
    "POST /api/submissions/check-anonymity/": op("M2 Soumissions", "Analyse préalable d'anonymat", body=S + "SubmissionCreateSerializer", media="multipart/form-data", codes=(200, 400, 429)),
    "GET /api/submissions/{pk}/": op("M2 Soumissions", "Détail d'une communication", codes=(200, 404)),
    "POST /api/submissions/{pk}/revision/": op("M2 Soumissions", "Déposer la version révisée (bonus)", body=S.replace("serializers.", "revision.") + "RevisionSerializer", media="multipart/form-data", codes=(200, 400, 404), note="Uniquement après « révision mineure ». La décision revient au président."),
    "GET /api/submissions/{pk}/receipt/": op("M2 Soumissions", "Accusé de réception"),
    "GET /api/submissions/{pk}/receipt-pdf/": op("M2 Soumissions", "Accusé de réception PDF", note=PDF),
    "GET /api/submissions/{pk}/report/": op("M2 Soumissions", "Rapport d'évaluation anonymisé", codes=(200, 400, 404)),
    "GET /api/committee/submissions/": op("M2 Président", "Communications du comité"),
    "GET /api/committee/submissions/dashboard/": op("M2 Président", "Avancement et divergences", query=("event",)),
    "GET /api/committee/submissions/{pk}/": op("M2 Président", "Dossier complet", codes=(200, 404)),
    "POST /api/committee/submissions/{pk}/assign/": op("M2 Président", "Assigner les évaluateurs", codes=(200, 400)),
    "POST /api/committee/submissions/{pk}/decide/": op("M2 Président", "Décider, avec motif", body=S + "DecisionSerializer", codes=(200, 400, 404)),
    "POST /api/committee/submissions/{pk}/remind/": op("M2 Président", "Relancer les évaluateurs"),
    "GET /api/reviewer/assignments/": op("M2 Évaluateur", "Mes affectations (anonymes)"),
    "GET /api/reviewer/assignments/{pk}/": op("M2 Évaluateur", "Communication anonyme", codes=(200, 404)),
    "GET /api/reviewer/assignments/{pk}/criteria/": op("M2 Évaluateur", "Critères pondérés"),
    "GET /api/reviewer/assignments/{pk}/review/": op("M2 Évaluateur", "Mon évaluation", codes=(200, 404)),
    "POST /api/reviewer/assignments/{pk}/review/": op("M2 Évaluateur", "Rendre l'évaluation", body=S + "ReviewCreateSerializer", codes=(201, 400)),
    "POST /api/reviewer/assignments/{pk}/declare-conflict/": op("M2 Évaluateur", "Déclarer un conflit d'intérêt", body=fields(reason="string")),
    "GET /api/reviewer/assignments/{pk}/download-link/": op("M2 Évaluateur", "Lien signé temporaire (5 min)"),
    "GET /api/reviewer/assignments/{pk}/download/": op("M2 Évaluateur", "PDF anonyme", query=("token",), codes=(200, 403, 404), note=PDF),
    # M3
    "GET /api/programs/events/": op("M3 Programme", "Mes programmes"),
    "GET /api/programs/events/{event_id}/sessions/": op("M3 Programme", "Sessions"),
    "POST /api/programs/events/{event_id}/sessions/": op("M3 Programme", "Créer une session", body=P + "SessionCreateSerializer", codes=(201, 400, 403)),
    "GET /api/programs/sessions/{session_id}/": op("M3 Programme", "Détail d'une session"),
    "PATCH /api/programs/sessions/{session_id}/update/": op("M3 Programme", "Modifier avec motif", body=P + "SessionUpdateSerializer", codes=(200, 400)),
    "POST /api/programs/sessions/{session_id}/communications/": op("M3 Programme", "Programmer une communication", body=P + "AddCommunicationSerializer", codes=(201, 400)),
    "GET /api/programs/events/{event_id}/eligible-submissions/": op("M3 Programme", "Communications acceptées à placer"),
    "GET /api/programs/events/{event_id}/guests/": op("M3 Programme", "Invités"),
    "POST /api/programs/events/{event_id}/guests/": op("M3 Programme", "Ajouter un invité", body=P + "ScientificGuestCreateSerializer", codes=(201, 400)),
    "GET /api/programs/events/{event_id}/settings/": op("M3 Programme", "Date limite des auteurs (RG-08)"),
    "PATCH /api/programs/events/{event_id}/settings/": op("M3 Programme", "Modifier la date limite", body=P + "AuthorDeadlineSerializer", codes=(200, 400)),
    "POST /api/programs/events/{event_id}/publish/": op("M3 Programme", "Publier le programme", codes=(200, 400)),
    "GET /api/programs/public/{slug}/": op("M3 Programme", "Programme public", PUBLIC, codes=(200, 404)),
    # M4
    "GET /api/payments/events/{event_id}/categories/": op("M4 Inscriptions", "Tarifs", PUBLIC),
    "GET /api/payments/events/{event_id}/availability/": op("M4 Inscriptions", "Places en présentiel", PUBLIC),
    "POST /api/payments/events/{event_id}/register/": op("M4 Inscriptions", "S'inscrire", PUBLIC, REGISTER, codes=(201, 400, 409, 429)),
    "POST /api/payments/events/{event_id}/waitlist/": op("M4 Inscriptions", "Rejoindre la liste d'attente (bonus)", PUBLIC, fields(full_name="string", email="string", category_id="integer", consent="boolean"), codes=(201, 400, 409, 429)),
    "GET /api/m1/events/{event_id}/waitlist/": op("M4 Inscriptions", "Capacité et liste d'attente (organisateur)", codes=(200, 403, 404)),
    "PUT /api/m1/events/{event_id}/waitlist/": op("M4 Inscriptions", "Changer la capacité et attribuer les places", body="payments_api.waitlist.CapacitySerializer", codes=(200, 400, 403, 404)),
    "GET /api/payments/registrations/{reference}/visa-letter/": op("M6 Éditions", "Lettre d'invitation pour visa (bonus)", PUBLIC, codes=(200, 403, 404), note=PDF),
    "POST /api/m1/events/{event_id}/change/": op("M1 Événements", "Annuler ou reporter (bonus)", body=E + "lifecycle.ChangeSerializer", codes=(200, 400, 403, 404), note="Prévient inscrits, auteurs et comités ; journalisé."),
    "POST /api/m1/events/{event_id}/new-edition/": op("M1 Événements", "Créer l'édition suivante (bonus)", body=E + "lifecycle.EditionSerializer", codes=(201, 400, 403, 404)),
    "GET /api/m1/events/{event_id}/needs/": op("M4 Inscriptions", "Repas et besoins des participants (bonus)", codes=(200, 403, 404)),
    "GET /api/m1/events/{event_id}/documents/": op("M1 Événements", "Documents joints", codes=(200, 404)),
    "POST /api/m1/events/{event_id}/documents/": op("M1 Événements", "Joindre un document (brouillon)", body=E + "documents.UploadSerializer", media="multipart/form-data", codes=(201, 400, 404), note="PDF, DOC ou DOCX, 10 Mo au plus, contenu vérifié."),
    "GET /api/m1/events/{event_id}/documents/{document_id}/": op("M1 Événements", "Télécharger un document", codes=(200, 404)),
    "DELETE /api/m1/events/{event_id}/documents/{document_id}/": op("M1 Événements", "Retirer un document", codes=(204, 400, 404)),
    "GET /api/m1/events/{event_id}/tariffs/": op("M4 Inscriptions", "Tarifs de l'organisateur"),
    "PUT /api/m1/events/{event_id}/tariffs/": op("M4 Inscriptions", "Modifier un tarif avec motif", body=E + "tariffs.TariffSerializer", codes=(200, 400, 403)),
    "POST /api/payments/registrations/{reference}/checkout/": op(Y, "Ouvrir une commande", PUBLIC, codes=(200, 404, 409), note="Renvoie `payment_url`, la page de la passerelle."),
    "GET /api/payments/satim/{token}/": op(Y, "Page de la passerelle", PUBLIC, codes=(200, 404), note="Page HTML. Commande valable 30 minutes."),
    "POST /api/payments/satim/{token}/": op(Y, "Valider la carte de test", PUBLIC, fields(card="string"), media="application/x-www-form-urlencoded", codes=(200, 404), note="4000000000000002 est refusée, tout autre numéro à 16 chiffres est accepté. Aucune donnée de carte n'est enregistrée."),
    "POST /api/payments/webhook/": op(Y, "Webhook signé et idempotent", PUBLIC, fields(order="string", reference="string", status=["SUCCESS", "FAILED"], signature="string"), codes=(200, 400, 403, 404), note="`signature` : HMAC SHA-256 de `order|reference|status`. Une commande n'est appliquée qu'une fois (`duplicate: true` ensuite)."),
    "POST /api/payments/registrations/{reference}/pay/": op(Y, "Simulation directe (développement)", PUBLIC, fields(outcome_opt=["success", "fail"]), codes=(200, 400, 404, 409)),
    "GET /api/payments/registrations/{reference}/status/": op("M4 Inscriptions", "Statut de l'inscription (bonus)", PUBLIC, codes=(200, 404), note="Paiement, annulation, remboursement, possibilité d'annuler."),
    "POST /api/payments/registrations/{reference}/cancel/": op("M4 Inscriptions", "Annuler l'inscription, remboursement simulé (bonus)", PUBLIC, codes=(200, 404, 409), note="Refusée si déjà annulée, pointé ou événement commencé. Libère la place et l'hébergement."),
    "GET /api/payments/registrations/{reference}/lodging/": op("M4 Inscriptions", "Hébergements et réservation (bonus)", PUBLIC, codes=(200, 404)),
    "POST /api/payments/registrations/{reference}/lodging/": op("M4 Inscriptions", "Réserver ou changer d'hébergement (bonus)", PUBLIC, fields(lodging_id="integer"), codes=(200, 400, 403, 404, 409), note="Payé et en présentiel ; 409 si le quota est atteint."),
    "DELETE /api/payments/registrations/{reference}/lodging/": op("M4 Inscriptions", "Libérer l'hébergement (bonus)", PUBLIC, codes=(200, 404)),
    "GET /api/payments/events/{event_id}/hebergements/": op("M6 Éditions", "Hébergements et occupation (organisateur)", codes=(200, 403, 404)),
    "POST /api/payments/events/{event_id}/hebergements/": op("M6 Éditions", "Créer un hébergement (organisateur)", body=fields(name="string", places="integer", description_opt="string"), codes=(201, 400, 403, 404)),
    "DELETE /api/payments/events/{event_id}/hebergements/{pk}/": op("M6 Éditions", "Supprimer un hébergement sans réservation", codes=(204, 403, 404, 409)),
    "GET /api/payments/events/{event_id}/hebergements.csv": op("M6 Éditions", "Liste des hébergés CSV", codes=(200, 403, 404)),
    "GET /api/payments/events/{event_id}/livre-actes.pdf": op("M6 Éditions", "Livre d'actes PDF (bonus)", codes=(200, 400, 403, 404), note=PDF),
    "GET /api/payments/events/{event_id}/rapport-final.pdf": op("M6 Éditions", "Rapport final PDF : bilans participatif, financier, scientifique (bonus)", codes=(200, 403, 404), note=PDF),
    "GET /api/payments/events/{event_id}/archive.zip": op("M6 Éditions", "Archive ZIP avec empreintes sha256 (bonus)", codes=(200, 403, 404)),
    "GET /api/payments/events/{event_id}/depots/": op("M6 Éditions", "Dépôts BIB et ASJP effectués (bonus)", codes=(200, 403, 404)),
    "POST /api/payments/events/{event_id}/depots/": op("M6 Éditions", "Déposer les actes : BIB puis ASJP, simulé (bonus)", body=fields(target=["BIB", "ASJP"]), codes=(200, 201, 400, 403, 404, 409), note="Idempotent ; l'ASJP exige un dépôt BIB préalable."),
    "GET /api/payments/registrations/{reference}/receipt/": op("M4 Inscriptions", "Reçu PDF", PUBLIC, codes=(200, 404), note=PDF),
    "GET /api/payments/registrations/{reference}/badge/": op("M4 Inscriptions", "Badge PDF avec QR", PUBLIC, codes=(200, 403, 404), note=PDF),
    "GET /api/payments/registrations/{reference}/verify/": op("M4 Inscriptions", "Vérifier une inscription", PUBLIC, codes=(200, 404)),
    "POST /api/payments/registrations/{reference}/check-in/": op("M4 Pointage", "Pointer (ATS ou bénévole)", codes=(200, 400, 403, 404)),
    "GET /api/payments/join/{token}/": op("M4 Pointage", "Lien personnel de connexion", PUBLIC, codes=(200, 403, 404), note="Page HTML."),
    "POST /api/payments/join/{token}/": op("M4 Pointage", "Rejoindre : vaut pointage", PUBLIC, codes=(200, 403, 404)),
    "GET /api/payments/ats/events/": op("M4 Pointage", "Événements de l'agent ATS", codes=(200, 403)),
    "GET /api/payments/ats/events/{event_id}/registrations/": op("M4 Pointage", "Inscrits et présences", codes=(200, 403)),
    "GET /api/payments/ats/events/{event_id}/export/": op("M6 Éditions", "Liste des participants CSV", codes=(200, 403)),
    # M5, M6, M7
    "GET /api/notifications/": op("M5 Notifications", "Mes notifications et non-lus"),
    "POST /api/notifications/{pk}/read/": op("M5 Notifications", "Marquer comme lue", codes=(200, 404)),
    "POST /api/notifications/read-all/": op("M5 Notifications", "Tout marquer comme lu"),
    "GET /api/programs/public/{slug}/programme.pdf": op("M6 Éditions", "Programme PDF", PUBLIC, codes=(200, 404), note=PDF),
    "GET /api/programs/public/{slug}/resumes.pdf": op("M6 Éditions", "Livre des résumés", PUBLIC, codes=(200, 404), note=PDF),
    "GET /api/programs/events/{event_id}/participants.pdf": op("M6 Éditions", "Participants PDF", codes=(200, 403), note=PDF),
    "GET /api/programs/events/{event_id}/emargement.pdf": op("M6 Éditions", "Feuilles d'émargement", codes=(200, 403, 404), note=PDF),
    "GET /api/attestations/mine/": op("M6 Attestations", "Mes attestations"),
    "POST /api/attestations/events/{event_id}/issue/": op("M6 Attestations", "Délivrer après l'événement", codes=(200, 400, 403)),
    "GET /api/attestations/{code}/pdf/": op("M6 Attestations", "Attestation PDF", PUBLIC, codes=(200, 404), note=PDF),
    "GET /api/payments/registrations/{reference}/certificate/": op("M6 Attestations", "Attestation de participation", PUBLIC, codes=(200, 403, 404), note=PDF),
    "GET /api/payments/certificates/{code}/verify/": op("M6 Attestations", "Vérification publique par QR", PUBLIC, codes=(200, 404)),
    "GET /api/dashboards/organizer/": op("M7 Tableaux de bord", "Organisateur", codes=(200, 403)),
    "GET /api/dashboards/faculty/": op("M7 Tableaux de bord", "Faculté (N2)", codes=(200, 403)),
    "GET /api/dashboards/rectorate/": op("M7 Tableaux de bord", "Rectorat (N3)", codes=(200, 403)),
}

# Vues Django simples : la methode n'est pas lisible dans le routeur.
PLAIN = {
    "register_external": "post", "m1_csrf": "get", "m1_login": "post",
    "m1_me": "get", "m1_logout": "post", "checkout": "post",
    "gateway": "get post", "webhook": "post", "join": "get post",
    "categories": "get", "register": "post", "availability": "get",
    "pay": "post", "receipt": "get", "join_waitlist": "post", "visa_letter": "get", "verify": "get", "badge": "get",
    "certificate": "get", "verify_certificate": "get",
    "status": "get", "cancel": "post", "hebergement": "get post delete",
}
METHODS = ("get", "post", "put", "patch", "delete")


def clean(route):
    route = route.replace("^", "").replace("$", "")
    route = re.sub(r"\(\?P<(\w+)>[^)]*\)", r"{\1}", route)
    route = re.sub(r"<(?:\w+:)?(\w+)>", r"{\1}", route)
    return "/" + route


def methods_of(callback):
    cls = getattr(callback, "cls", None)
    if cls is None:
        return PLAIN.get(callback.__name__, "").split()
    allowed = [m for m in cls.http_method_names if m in METHODS]
    actions = getattr(callback, "actions", None)
    if actions:
        return [m for m in actions if m in allowed]
    return [m for m in allowed if hasattr(cls, m)]


def routes(patterns=None, prefix=""):
    """Operations reellement servies sous /api/."""
    for item in patterns if patterns is not None else get_resolver().url_patterns:
        route = prefix + str(item.pattern)
        if not isinstance(item, URLPattern):
            yield from routes(item.url_patterns, route)
            continue
        path = clean(route)
        if (
            not path.startswith("/api/") or "{format}" in path
            or "format>" in route or path.startswith("/api/docs/")
            or path in ("/api/", "/api/m1/")
        ):
            continue
        for method in methods_of(item.callback):
            yield method.upper(), path


def schema_of(field):
    if isinstance(field, serializers.ListSerializer):
        return {"type": "array", "items": schema_of(field.child)}
    if isinstance(field, serializers.Serializer):
        return object_of(field)
    if isinstance(field, serializers.ListField):
        return {"type": "array", "items": schema_of(field.child)}
    if isinstance(field, serializers.ManyRelatedField):
        return {"type": "array", "items": {"type": "integer"}}
    if isinstance(field, serializers.RelatedField):
        return {"type": "integer"}
    if isinstance(field, serializers.ChoiceField):
        return {"type": "string", "enum": [str(key) for key in field.choices]}
    for kind, schema in (
        (serializers.BooleanField, {"type": "boolean"}),
        (serializers.IntegerField, {"type": "integer"}),
        (serializers.DecimalField, {"type": "string", "format": "decimal"}),
        (serializers.DateTimeField, {"type": "string", "format": "date-time"}),
        (serializers.FileField, {"type": "string", "format": "binary"}),
        (serializers.EmailField, {"type": "string", "format": "email"}),
        (serializers.JSONField, {}),
    ):
        if isinstance(field, kind):
            return dict(schema)
    return {"type": "string"}


def object_of(serializer):
    properties, required = {}, []
    for name, field in serializer.fields.items():
        if field.read_only:
            continue
        properties[name] = schema_of(field)
        if field.required:
            required.append(name)
    result = {"type": "object", "properties": properties}
    if required:
        result["required"] = required
    return result


STATUS = {
    200: "Succès", 201: "Créé", 204: "Supprimé", 400: "Données refusées",
    401: "Non connecté", 403: "Accès refusé", 404: "Introuvable",
    409: "Conflit", 429: "Trop de requêtes",
}


def build():
    paths = {}
    for method, path in sorted(set(routes()), key=lambda item: item[1]):
        info = OPERATIONS.get(f"{method} {path}")
        if info is None:
            continue
        codes = set(info["codes"])
        if info["auth"]:
            codes.add(403)
        entry = {
            "tags": [info["tag"]],
            "summary": info["summary"],
            "security": info["auth"],
            "responses": {str(c): {"description": STATUS[c]} for c in sorted(codes)},
        }
        if info["note"]:
            entry["description"] = info["note"]
        parameters = [
            {"name": name, "in": "path", "required": True, "schema": {"type": "string"}}
            for name in re.findall(r"{(\w+)}", path)
        ] + [
            {"name": name, "in": "query", "required": False, "schema": {"type": "string"}}
            for name in info["query"]
        ]
        if parameters:
            entry["parameters"] = parameters
        body = info["body"]
        if body:
            schema = object_of(import_string(body)()) if isinstance(body, str) else body
            entry["requestBody"] = {
                "required": True, "content": {info["media"]: {"schema": schema}},
            }
        paths.setdefault(path, {})[method.lower()] = entry
    return {
        "openapi": "3.0.3",
        "info": {
            "title": "Chinguett — Manifestations scientifiques (R6)",
            "version": "1.0",
            "description": (
                "API de la plateforme. Authentification par session Django : "
                "appeler `/api/m1/auth/csrf/`, puis `/api/m1/auth/login/`, et "
                "envoyer l'en-tête `X-CSRFToken` sur les écritures. Le paiement "
                "est simulé : aucun paiement réel."
            ),
        },
        "components": {"securitySchemes": {"session": {
            "type": "apiKey", "in": "cookie", "name": "sessionid",
        }}},
        "paths": paths,
    }

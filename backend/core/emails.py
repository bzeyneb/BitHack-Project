"""Mise en forme des e-mails : un modele HTML par situation, plus le texte brut."""
from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.template.loader import render_to_string
from django.utils import timezone

BRAND = "Chinguett"

# modele -> (couleur, surtitre, libelle du bouton, chemin du bouton)
TEMPLATES = {
    "validation": ("#4338CA", "Circuit de validation", "Ouvrir la plateforme", "/"),
    "invitation": ("#7C3AED", "Invitation", "Répondre à l'invitation", "/"),
    "invitation_externe": ("#7C3AED", "Comité scientifique", "Répondre à l'invitation", "/"),
    "soumission": ("#2563EB", "Communications", "Suivre mon dossier", "/"),
    "evaluation": ("#0F766E", "Évaluation en double aveugle", "Voir mes évaluations", "/"),
    "decision": ("#151E42", "Comité scientifique", "Consulter la décision", "/"),
    "paiement_confirme": ("#15803D", "Inscription confirmée", "Ouvrir la plateforme", "/"),
    "paiement_echoue": ("#B91C1C", "Paiement", "Reprendre mon inscription", "/"),
    "attestation": ("#A16207", "Document officiel", "Voir mon attestation", "/"),
    "programme": ("#0369A1", "Programme scientifique", "Consulter le programme", "/"),
    "rappel": ("#C2410C", "Rappel", "Ouvrir la plateforme", "/"),
    "general": ("#151E42", "Information", "Ouvrir la plateforme", "/"),
}

BY_KIND = {
    "VALIDATION": "validation",
    "INVITATION": "invitation",
    "SUBMISSION": "soumission",
    "REVIEW": "evaluation",
    "DECISION": "decision",
    "DOCUMENT": "attestation",
    "REMINDER": "rappel",
    "EVENT": "programme",
    "REGISTRATION": "paiement_confirme",
}


def choose(kind, title):
    lowered = title.lower()
    if "programme" in lowered and "retirée" not in lowered:
        return "programme"
    if kind == "PAYMENT":
        failed = "échoué" in lowered or "echoue" in lowered
        return "paiement_echoue" if failed else "paiement_confirme"
    return BY_KIND.get(kind, "general")


def render(title, message, *, kind="", template="", event=None, name="",
           details=(), action_url="", action_label=""):
    """Renvoie (texte brut, HTML)."""
    template = template or choose(kind, title)
    accent, eyebrow, label, path = TEMPLATES[template]
    frontend = settings.FRONTEND_URL.rstrip("/")
    context = {
        "brand": BRAND,
        "title": title,
        "message": message,
        "name": name,
        "accent": accent,
        "eyebrow": eyebrow,
        "event": event,
        "details": [(k, v) for k, v in details if v],
        "action_url": action_url or frontend + path,
        "action_label": action_label or label,
        "year": timezone.localdate().year,
    }
    html = render_to_string(f"emails/{template}.html", context)
    lines = [f"Bonjour {name},".replace(" ,", ","), "", message]
    lines += [""] + [f"{key} : {value}" for key, value in context["details"]]
    lines += ["", f"{context['action_label']} : {context['action_url']}",
              "", f"L'équipe {BRAND}"]
    return "\n".join(lines), html


def build(address, subject, message, **options):
    text, html = render(subject, message, **options)
    mail = EmailMultiAlternatives(subject, text, settings.DEFAULT_FROM_EMAIL, [address])
    mail.attach_alternative(html, "text/html")
    return mail

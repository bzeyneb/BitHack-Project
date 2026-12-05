"""Charge le jeu de demonstration (kit) en une seule commande.

    python manage.py seed_demo                       # 4 dossiers en brouillon
    python manage.py seed_demo --publier-conference  # conference deja publiee

La commande est rejouable : elle complete ce qui manque sans ecraser
l'avancement. Pour repartir de zero, utiliser une base vide.

Les fichiers du kit officiel ne sont pas dans le depot : les donnees sont
reconstruites d'apres le cahier des charges.

Le calendrier est reconstruit avec des dates usuelles.
"""
import io
import os
from datetime import timedelta
from decimal import Decimal

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.files.base import ContentFile
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone
from django.utils.text import slugify
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

from accounts.models import Institution, UserProfile
from core.notifications import muted
from events.models import (
    CalendarPeriod, CommitteeMember, Room, Event, OrganisationMember, Theme, Validation,
)
from events.organisation import register_volunteer
from payments_api.models import EventATS, EventCapacity
from programs.models import ScientificGuest
from registrations.models import Payment, Registration, RegistrationCategory
from submissions.evaluation import calculate_weighted_score
from submissions.models import (
    Review,
    ReviewAssignment,
    Submission,
    SubmissionAuthor,
)

User = get_user_model()

# Mot de passe des comptes de demonstration, pour le developpement local
# uniquement. Hors DEBUG, la variable DEMO_PASSWORD est obligatoire.
LOCAL_DEMO_PASSWORD = "Demo-PUI-2026!"

CONFERENCE_SLUG = "kit-conference-internationale-ia"

UNIVERSITY = "Université Badji Mokhtar Annaba"

# faculte -> (departements, laboratoire)
FACULTIES = {
    "Faculté de Technologie": (["Informatique", "Électronique"], "LabGED"),
    "Faculté des Sciences": (["Mathématiques", "Physique"], "LaPS"),
    "Faculté de Médecine": (["Médecine", "Pharmacie"], "LRM"),
    "Faculté de Droit": (["Droit public", "Droit privé"], "LERJ"),
    "Faculté des Sciences Économiques": (["Économie", "Gestion"], "LAREE"),
    "Faculté des Lettres et Langues": (["Arabe", "Français"], "LIPED"),
    "Faculté des Sciences de la Terre": (["Géologie", "Mines"], "LSTE"),
    "Faculté des Sciences Humaines": (["Sociologie", "Psychologie"], "LSHS"),
}
MAIN_FACULTY = "Faculté de Technologie"

EXTERNALS = {
    "usthb": ("USTHB Alger", "Algérie"),
    "nktt": ("Université de Nouakchott", "Mauritanie"),
    "tunis": ("Université de Tunis El Manar", "Tunisie"),
    "oran": ("Université d'Oran 1", "Algérie"),
}

# identifiant -> (prenom, nom, groupe, institution)
ACCOUNTS = {
    "dir.labo": ("Karim", "Benali", "N4", "lab"),
    "chef.dept": ("Samira", "Haddad", "N1", "info"),
    "enseignant": ("Yacine", "Merabet", "A2", "info"),
    "president": ("Nadia", "Cherif", "A2", "math"),
    "eval.interne": ("Omar", "Saidi", "A2", "elec"),
    "eval.interne2": ("Leila", "Mansouri", "A2", "phys"),
    "eval.interne3": ("Farid", "Boukhalfa", "A2", "math"),
    "eval.externe": ("Mariem", "Ould Ahmed", None, "tunis"),
    "eval.externe2": ("Hichem", "Belkacem", None, "oran"),
    "auteur.externe": ("Aminata", "Sow", None, "nktt"),
    "etudiant": ("Rania", "Khelifi", "A1", "info"),
    "ats.accueil": ("Mourad", "Ziani", "A3", "lab"),
    "doyen": ("Abdelkader", "Brahimi", "N2", "faculty"),
    "rectorat": ("Houria", "Lamri", "N3", "university"),
    "orga.president": ("Sofia", "Haddou", "A2", "lab"),
    "tresorier": ("Bilal", "Amrane", "A3", "lab"),
    "logistique": ("Yasmine", "Ferhi", "A3", "lab"),
    "communication": ("Riad", "Mokrani", "A2", "info"),
    "benevole1": ("Ines", "Boudiaf", "A1", "info"),
    "benevole2": ("Adam", "Zerrouki", "A1", "info"),
    "benevole3": ("Sara", "Hamdi", "A1", "elec"),
}

EXPERTISE = {
    "president": "Intelligence artificielle, systèmes distribués",
    "eval.interne": "Apprentissage profond, vision, santé",
    "eval.interne2": "Cybersécurité, détection d'intrusions, réseaux",
    "eval.interne3": "Science des données, statistiques, fouille de données",
    "eval.externe": "Apprentissage automatique, traitement du langage arabe",
    "eval.externe2": "Internet des objets, cloud, sécurité",
}

THEMES = [
    "Intelligence artificielle",
    "Cybersécurité",
    "Science des données",
    "Internet des objets et cloud",
]

CRITERIA = [
    {"name": "Originalité", "weight": 25},
    {"name": "Qualité scientifique", "weight": 30},
    {"name": "Méthodologie", "weight": 25},
    {"name": "Clarté", "weight": 20},
]

# (titre, theme, auteur principal, institution, scenario)
# auteur principal : identifiant d'un compte, sinon nom complet
SUBMISSIONS = [
    ("Apprentissage profond pour l'imagerie médicale", 0,
     "auteur.externe", "nktt", "soumise"),
    ("Traitement automatique du hassaniya", 0,
     "auteur.externe", "nktt", "acceptee_inscrit"),
    ("Corpus bilingues pour l'enseignement", 2,
     "Sofiane Amrani", "usthb", "refusee"),
    ("Détection d'intrusions par ensembles de modèles", 1,
     "auteur.externe", "nktt", "divergence"),
    ("Capteurs sobres pour l'agriculture saharienne", 3,
     "Meriem Toumi", "usthb", "acceptee_sans_inscrit"),
    ("Chiffrement léger pour objets connectés", 1,
     "Walid Ferhat", "usthb", "en_evaluation"),
    ("Prévision de la consommation électrique", 2,
     "Amel Djebbar", "lab", "en_evaluation"),
    ("Segmentation d'images satellitaires", 0,
     "Nassim Rahmani", "lab", "soumise"),
    ("Migration vers le cloud universitaire", 3,
     "Sabrina Kaci", "lab", "soumise"),
    ("Analyse des traces d'apprentissage", 2,
     "Idir Ait Ali", "lab", "soumise"),
    ("Hameçonnage ciblé en langue arabe", 1,
     "Cheikh Diallo", "nktt", "soumise"),
    ("Réseaux de neurones sur microcontrôleurs", 3,
     "Lina Messaoudi", "usthb", "soumise"),
]

# Compte technique, sans connexion possible : depositaire des communications
# dont l'auteur n'a pas de compte. Sans lui, un compte de demonstration verrait
# les communications d'autres personnes.
ARCHIVE_ACCOUNT = "depot.kit"

PRICES = {"PRESENTER": 6000, "AUDITOR": 3000, "STUDENT": 1000}
ONLINE_PRICES = {"PRESENTER": 4000, "AUDITOR": 2000, "STUDENT": 500}


def email_for(name):
    slug = name.lower().replace(" ", ".").replace("'", "")
    return f"{slug}@example.com"


def make_pdf(title, lines):
    buffer = io.BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=A4)
    pdf.setFont("Helvetica-Bold", 14)
    pdf.drawString(60, 780, title[:70])
    pdf.setFont("Helvetica", 11)
    for index, line in enumerate(lines):
        pdf.drawString(60, 750 - 18 * index, line)
    pdf.save()
    return buffer.getvalue()


class Command(BaseCommand):
    help = "Charge le jeu de demonstration complet (rejouable)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--publier-conference",
            action="store_true",
            help="Publie directement la conference (etapes 2 a 8).",
        )

    @muted()
    @transaction.atomic
    def handle(self, *args, **options):
        password = os.environ.get("DEMO_PASSWORD")
        if not password:
            if not settings.DEBUG:
                raise CommandError(
                    "DEMO_PASSWORD est obligatoire hors mode DEBUG."
                )
            password = LOCAL_DEMO_PASSWORD

        self.now = timezone.now()
        call_command("setup_roles", stdout=io.StringIO())

        self.seed_calendar()
        institutions = self.seed_institutions()
        self.seed_rooms(institutions)
        users = self.seed_users(institutions, password)
        events = self.seed_events(institutions, users)
        conference = events["conference"]

        themes = [
            Theme.objects.get_or_create(event=conference, name=name)[0]
            for name in THEMES
        ]
        members = self.seed_committee(conference, users)
        categories = self.seed_categories(conference)
        submissions = self.seed_submissions(
            conference, themes, members, users, institutions
        )
        self.seed_guests(conference, categories)
        self.seed_registrations(conference, categories, submissions)

        self.seed_organisation(conference, users)
        EventCapacity.objects.get_or_create(
            event=conference, defaults={"onsite_capacity": 100}
        )
        EventATS.objects.get_or_create(
            event=conference, user=users["ats.accueil"]
        )

        if options["publier_conference"]:
            self.publish(conference, users)

        conference.refresh_from_db()
        self.stdout.write(self.style.SUCCESS("Jeu de demonstration charge."))
        self.stdout.write(
            f"Conference #{conference.pk} : {conference.get_status_display()}"
        )
        self.stdout.write("Comptes : " + ", ".join(ACCOUNTS))
        self.stdout.write(
            "Mot de passe : voir LOCAL_DEMO_PASSWORD dans seed_demo.py "
            "ou la variable DEMO_PASSWORD."
        )

    # ------------------------------------------------------------------

    def institution(self, name, kind, parent=None, country="Algérie"):
        return Institution.objects.get_or_create(
            name=name,
            type=kind,
            parent=parent,
            defaults={"country": country},
        )[0]

    def seed_institutions(self):
        kinds = Institution.InstitutionType
        university = self.institution(UNIVERSITY, kinds.UNIVERSITY)
        found = {"university": university}
        for faculty_name, (departments, lab_name) in FACULTIES.items():
            faculty = self.institution(faculty_name, kinds.FACULTY, university)
            created = [
                self.institution(
                    f"Département {name}", kinds.DEPARTMENT, faculty
                )
                for name in departments
            ]
            lab = self.institution(
                f"Laboratoire {lab_name}", kinds.LABORATORY, faculty
            )
            if faculty_name == MAIN_FACULTY:
                found.update(
                    faculty=faculty, info=created[0], elec=created[1], lab=lab
                )
            elif faculty_name == "Faculté des Sciences":
                found.update(math=created[0], phys=created[1])
        for key, (name, country) in EXTERNALS.items():
            found[key] = self.institution(
                name, kinds.EXTERNAL, country=country
            )
        return found

    def seed_users(self, institutions, password):
        users = {}
        for username, (first, last, group, place) in ACCOUNTS.items():
            user, _ = User.objects.get_or_create(
                username=username,
                defaults={
                    "first_name": first,
                    "last_name": last,
                    "email": f"{username}@example.com",
                },
            )
            user.set_password(password)
            user.is_active = True
            user.save()
            if group:
                user.groups.add(Group.objects.get(name=group))
            UserProfile.objects.update_or_create(
                user=user,
                defaults={
                    "institution": institutions[place],
                    "is_external": place in EXTERNALS,
                },
            )
            users[username] = user
        return users

    def seed_events(self, institutions, users):
        day = timedelta(days=1)
        types = Event.EventType
        # cle, slug, titre, type, organisateur, entite, debut (J+), jours
        rows = [
            ("conference", CONFERENCE_SLUG,
             "Conférence internationale sur l'IA et la cybersécurité",
             types.INTERNATIONAL, "dir.labo", "lab", 120, 2),
            ("seconde", "kit-conference-nationale-reseaux",
             "Conférence nationale sur les réseaux et systèmes",
             types.NATIONAL, "enseignant", "info", 120, 2),
            ("tardive", "kit-conference-internationale-tardive",
             "Conférence internationale sur les énergies intelligentes",
             types.INTERNATIONAL, "dir.labo", "lab", 60, 2),
            ("journee", "kit-journee-etude-genie-logiciel",
             "Journée d'étude sur le génie logiciel",
             types.STUDY_DAY, "enseignant", "info", 45, 0),
        ]
        events = {}
        for key, slug, title, kind, organizer, place, offset, length in rows:
            start = (self.now + offset * day).replace(
                hour=8, minute=0, second=0, microsecond=0
            )
            extra = {}
            if key == "conference":
                extra = {
                    "submission_start": self.now - 10 * day,
                    "submission_deadline": self.now + 10 * day,
                    "review_deadline": self.now + 30 * day,
                    "notification_date": self.now + 40 * day,
                    "review_criteria": CRITERIA,
                    "format": Event.Format.HYBRID,
                    "submission_instructions": (
                        "Résumé de 300 mots au plus, PDF original et PDF "
                        "anonymisé (10 Mo au plus)."
                    ),
                }
            events[key] = Event.objects.get_or_create(
                slug=slug,
                defaults={
                    "title": title,
                    "event_type": kind,
                    "organizer": users[organizer],
                    "institution": institutions[place],
                    "description": title + ".",
                    "objectives": (
                        "Diffuser les travaux récents et favoriser les "
                        "collaborations."
                    ),
                    "location": "Campus Sidi Amar, Annaba",
                    "start_date": start,
                    "end_date": start + length * day + timedelta(hours=9),
                    "estimated_budget": Decimal("850000"),
                    **extra,
                },
            )[0]
        return events

    def seed_rooms(self, institutions):
        """Les 6 salles du kit : 4 de l'entite, 2 proposees par R13."""
        rows = [
            ("Amphi A", "faculty", 200), ("Amphi B", "faculty", 120),
            ("Salle de conférences LabGED", "lab", 40),
            ("Salle 12", "info", 30),
            ("Auditorium central", None, 400), ("Salle R13-204", None, 60),
        ]
        busy = self.now.replace(month=6, day=10, hour=8, year=self.now.year + 1)
        for name, place, capacity in rows:
            Room.objects.get_or_create(
                name=name,
                defaults={
                    "source": Room.Source.ENTITY if place else Room.Source.R13,
                    "institution": institutions[place] if place else None,
                    "capacity": capacity,
                    "external_bookings": (
                        [[busy.isoformat(), (busy + timedelta(days=2)).isoformat()]]
                        if name == "Auditorium central" else []
                    ),
                },
            )

    def seed_calendar(self):
        """Periodes reconstruites a partir de dates usuelles (a ajuster
        dans l'admin avec le calendrier officiel)."""
        year = self.now.year + 1
        rows = [
            ("HOLIDAY", "Yennayer", (1, 12), (1, 12)),
            ("HOLIDAY", "Fête du Travail", (5, 1), (5, 1)),
            ("HOLIDAY", "Fête de l'Indépendance", (7, 5), (7, 5)),
            ("HOLIDAY", "Anniversaire de la Révolution", (11, 1), (11, 1)),
            ("EXAMS", "Examens du premier semestre", (1, 14), (1, 28)),
            ("VACATION", "Vacances de printemps", (3, 21), (4, 4)),
            ("VACATION", "Vacances d'été", (7, 15), (8, 31)),
        ]
        for kind, label, first, last in rows:
            CalendarPeriod.objects.get_or_create(
                label=label,
                start_date=self.now.date().replace(year=year, month=first[0], day=first[1]),
                defaults={
                    "kind": kind,
                    "end_date": self.now.date().replace(year=year, month=last[0], day=last[1]),
                },
            )

    def seed_organisation(self, conference, users):
        roles = {
            "orga.president": "PRESIDENT",
            "tresorier": "TREASURER",
            "logistique": "LOGISTICS",
            "communication": "COMMUNICATION",
            "benevole1": "VOLUNTEER",
            "benevole2": "VOLUNTEER",
            "benevole3": "VOLUNTEER",
        }
        for username, role in roles.items():
            OrganisationMember.objects.get_or_create(
                event=conference, user=users[username],
                defaults={"role": role},
            )
            if role == "VOLUNTEER":
                register_volunteer(conference, users[username])

    def seed_committee(self, conference, users):
        members = {}
        for username, expertise in EXPERTISE.items():
            role = (
                CommitteeMember.Role.PRESIDENT
                if username == "president"
                else CommitteeMember.Role.REVIEWER
            )
            members[username] = CommitteeMember.objects.get_or_create(
                event=conference,
                user=users[username],
                defaults={
                    "role": role,
                    "affiliation": users[username].profile.institution,
                    "expertise": expertise,
                    "invitation_status": (
                        CommitteeMember.InvitationStatus.ACCEPTED
                    ),
                    "accepted_at": self.now,
                },
            )[0]
        return members

    def seed_categories(self, conference):
        categories = {
            name: RegistrationCategory.objects.get_or_create(
                event=conference, name=name,
                defaults={"price": price, "online_price": ONLINE_PRICES[name]}
            )[0]
            for name, price in PRICES.items()
        }
        # Inactive : l'inscription publique ne doit pas proposer la gratuite.
        categories["GUEST"] = RegistrationCategory.objects.get_or_create(
            event=conference,
            name="GUEST",
            defaults={"price": 0, "is_active": False},
        )[0]
        return categories

    def seed_submissions(
        self, conference, themes, members, users, institutions
    ):
        created = {}
        for title, theme, author, place, scenario in SUBMISSIONS:
            existing = Submission.objects.filter(
                event=conference, title=title
            ).first()
            if existing:
                self.repair_submitter(existing, users)
                created.setdefault(scenario, []).append(existing)
                continue

            account = users.get(author)
            name = account.get_full_name() if account else author
            email = account.email if account else email_for(author)
            abstract = (
                f"Cette communication présente une étude intitulée « {title} ». "
                f"Thème : {themes[theme].name}. Nous décrivons la méthode, "
                "les résultats obtenus et leurs limites."
            )
            submission = Submission(
                event=conference,
                theme=themes[theme],
                submitted_by=account or self.archive_user(),
                title=title,
                abstract=abstract,
                keywords=f"{themes[theme].name}, étude",
            )
            anonymous = make_pdf(title, ["Version anonymisée.", themes[theme].name])
            original = make_pdf(
                title, [name, institutions[place].name, themes[theme].name]
            )
            slug = f"kit-{slugify(title)[:40]}.pdf"
            submission.original_file.save(slug, ContentFile(original), save=False)
            submission.anonymous_file.save(slug, ContentFile(anonymous), save=False)
            submission.save()
            SubmissionAuthor.objects.create(
                submission=submission,
                full_name=name,
                email=email,
                institution=institutions[place],
                author_order=1,
            )
            self.apply_scenario(submission, scenario, members, users)
            created.setdefault(scenario, []).append(submission)
        return created

    def archive_user(self):
        user, created = User.objects.get_or_create(
            username=ARCHIVE_ACCOUNT,
            defaults={"email": f"{ARCHIVE_ACCOUNT}@example.com"},
        )
        if created:
            user.set_unusable_password()
            user.save()
        return user

    def repair_submitter(self, submission, users):
        """Corrige les bases chargees avec l'ancienne version du seed."""
        owner = users["auteur.externe"]
        principal = submission.authors.order_by("author_order").first()
        if (
            submission.submitted_by_id == owner.id
            and principal
            and principal.email.lower() != owner.email.lower()
        ):
            submission.submitted_by = self.archive_user()
            submission.save(update_fields=["submitted_by", "updated_at"])

    def apply_scenario(self, submission, scenario, members, users):
        if scenario == "soumise":
            return

        if scenario == "en_evaluation":
            for username in ("eval.interne", "eval.externe"):
                self.assign(submission, members[username])
            submission.status = Submission.Status.UNDER_REVIEW
            submission.save(update_fields=["status"])
            return

        recommendation = Review.Recommendation
        verdicts = {
            "divergence": [
                (recommendation.ACCEPT_ORAL, 85),
                (recommendation.REJECT, 35),
            ],
            "refusee": [
                (recommendation.REJECT, 40),
                (recommendation.REJECT, 45),
            ],
        }.get(
            scenario,
            [(recommendation.ACCEPT_ORAL, 80), (recommendation.ACCEPT_ORAL, 76)],
        )
        for username, (verdict, score) in zip(
            ("eval.interne", "eval.interne2"), verdicts
        ):
            assignment = self.assign(submission, members[username])
            scores = {item["name"]: str(score) for item in CRITERIA}
            Review.objects.create(
                assignment=assignment,
                recommendation=verdict,
                scores=scores,
                global_score=calculate_weighted_score(
                    criteria=CRITERIA, scores=scores
                ),
                author_comment="Merci de préciser le protocole expérimental.",
                confidential_comment="Avis réservé au président.",
            )
            assignment.status = ReviewAssignment.Status.COMPLETED
            assignment.save(update_fields=["status"])

        if scenario == "divergence":
            submission.status = Submission.Status.REVIEWED
        else:
            submission.status = Submission.Status.DECIDED
            submission.decided_by = users["president"]
            submission.decided_at = self.now
            if scenario == "refusee":
                submission.decision = Submission.Decision.REJECTED
            else:
                submission.decision = Submission.Decision.ACCEPTED
                submission.accepted_format = Submission.PresentationFormat.ORAL
        submission.save()

    def assign(self, submission, member):
        return ReviewAssignment.objects.create(
            submission=submission,
            reviewer=member,
            deadline=self.now + timedelta(days=15),
        )

    def seed_guests(self, conference, categories):
        guests = [
            ("Pr. Elena Rossi", "Politecnico di Milano",
             "IA de confiance", True),
            ("Pr. Mohamed Lemine", "Université de Nouakchott",
             "Souveraineté numérique", False),
        ]
        for name, affiliation, talk, remote in guests:
            email = email_for(name.replace("Pr. ", ""))
            registration = self.register(
                conference, categories["GUEST"], name, email, paid=True
            )
            ScientificGuest.objects.get_or_create(
                event=conference,
                email=email,
                defaults={
                    "full_name": name,
                    "affiliation": affiliation,
                    "talk_title": talk,
                    "is_remote": remote,
                    "registration": registration,
                },
            )

    def seed_registrations(self, conference, categories, submissions):
        """30 inscrits sur les 3 categories payantes (invites en plus)."""
        people = []
        # Auteurs inscrits. Celui de la communication acceptee_sans_inscrit
        # est volontairement absent (RG-08).
        for scenario in ("acceptee_inscrit", "divergence", "en_evaluation"):
            for submission in submissions.get(scenario, []):
                author = submission.authors.first()
                if all(author.email != person[1] for person in people):
                    people.append(
                        (author.full_name, author.email, "PRESENTER", True)
                    )

        for number in range(1, 31 - len(people)):
            category = "STUDENT" if number % 2 else "AUDITOR"
            people.append((
                f"Participant {number:02d}",
                f"participant{number:02d}@example.com",
                category,
                number % 5 != 0,
            ))

        for name, email, category, paid in people:
            self.register(conference, categories[category], name, email, paid)

    def register(self, event, category, name, email, paid):
        registration = Registration.objects.filter(
            event=event, email__iexact=email
        ).first()
        if registration:
            return registration
        registration = Registration.objects.create(
            event=event,
            full_name=name,
            email=email,
            category=category,
            amount=category.price,
            consent_at=self.now,
            payment_status=(
                Registration.PaymentStatus.PAID
                if paid
                else Registration.PaymentStatus.PENDING
            ),
        )
        if paid and category.price:
            Payment.objects.create(
                registration=registration,
                amount=category.price,
                status=Payment.Status.SUCCESS,
                confirmed_at=self.now,
            )
        return registration

    def publish(self, conference, users):
        if conference.status == Event.Status.PUBLISHED:
            return
        budget = Decimal("700000")
        code = "PUI-2026-001"
        for level, validator in (("N2", "doyen"), ("N3", "rectorat")):
            Validation.objects.create(
                event=conference,
                validator=users[validator],
                level=level,
                decision=Validation.Decision.APPROVED,
                comment="Avis favorable.",
                allocated_budget=budget if level == "N3" else None,
                budget_code=code if level == "N3" else "",
            )
        conference.status = Event.Status.PUBLISHED
        conference.submitted_at = self.now
        conference.published_at = self.now
        conference.approved_budget = budget
        conference.budget_code = code
        conference.save()

# BitHack 2.0 — Manifestations scientifiques (R6)

Django + DRF, React (Vite), PostgreSQL.

## Installation en une commande

Avec Docker Desktop démarré :

```bash
docker compose up --build
```

| Service | Adresse |
|---|---|
| Application | http://localhost:5173 |
| API et admin Django | http://localhost:8000/api/ et /admin/ |
| Documentation API (Swagger, paiement simulé compris) | http://localhost:8000/api/docs/ |
| E-mails de test (MailHog) | http://localhost:8025 |

La base est migrée et les données de démonstration sont chargées au démarrage.

## Installation sans Docker (SQLite)

```bash
python3 -m venv backend/.venv
backend/.venv/bin/pip install -r backend/requirements.txt
backend/.venv/bin/python backend/manage.py migrate
backend/.venv/bin/python backend/manage.py seed_demo
backend/.venv/bin/python backend/manage.py runserver
```

Créer un fichier `.env` à la racine :

```
DEBUG=True
CSRF_TRUSTED_ORIGINS=http://localhost:5173
```

Puis, dans un second terminal :

```bash
cd frontend && npm ci && npm run dev
```

## Comptes de démonstration

Mot de passe commun en local : constante `LOCAL_DEMO_PASSWORD` de
`backend/core/management/commands/seed_demo.py`. Hors mode DEBUG, la variable
`DEMO_PASSWORD` est obligatoire.

| Identifiant | Profil |
|---|---|
| `dir.labo` | Directeur de laboratoire, organisateur (N4) |
| `chef.dept` | Chef de département (N1) |
| `enseignant` | Enseignant, organisateur (A2) |
| `president` | Président du comité scientifique |
| `eval.interne`, `eval.interne2`, `eval.interne3` | Évaluateurs internes |
| `eval.externe`, `eval.externe2` | Évaluateurs externes |
| `auteur.externe` | Auteur externe (3 soumissions) |
| `etudiant` | Participant étudiant (A1) |
| `ats.accueil` | Agent d'accueil (A3) |
| `doyen` | Faculté (N2) |
| `rectorat` | Rectorat (N3) |
| `orga.president`, `tresorier`, `logistique`, `communication` | Comité d'organisation |
| `benevole1`, `benevole2`, `benevole3` | Bénévoles (scan des badges) |

## Déroulé de la démonstration

Les données démarrent avec 4 dossiers en brouillon (étape 1). Pour publier
directement la conférence :

```bash
python manage.py seed_demo --publier-conference
```

Changer de période (dates uniquement, les règles restent appliquées) :

```bash
python manage.py demo_phase appel        # appel ouvert
python manage.py demo_phase evaluation   # assignation et décisions
python manage.py demo_phase date-limite  # puis run_program_automation (RG-08)
python manage.py demo_phase termine      # attestations
```

Avec Docker, préfixer par `docker compose exec backend`.

## Paiement CIB simulé

`POST /api/payments/registrations/<référence>/checkout/` renvoie l'adresse de la
passerelle. La passerelle notifie `POST /api/payments/webhook/` avec
`order`, `reference`, `status` (`SUCCESS` ou `FAILED`) et une signature HMAC.
Une même commande n'est appliquée qu'une fois.

## Circuit de validation

Types, délais minimaux et passage au rectorat : table **Event type rules** de
l'admin Django (liste fixe, valeurs réglables).

## Tests

```bash
cd backend && python manage.py test
cd frontend && npm run lint && npm run build
```

## Schéma de base de données

Voir [docs/schema.md](docs/schema.md).

## Bonus

- **Version révisée** : après « révision mineure », l'auteur redépose ses deux PDF ; les anciens fichiers sont conservés et le président décide à nouveau.
- **Liste d'attente** : proposée quand le présentiel est complet ; l'organisateur augmente la capacité (page « Appel à communications ») et les places sont attribuées dans l'ordre, avec un e-mail.
- **Report et annulation** : motif obligatoire et journalisé, participants et comités prévenus ; une manifestation annulée n'accepte plus d'inscription ni de paiement.
- **Repas et besoins** : saisis à l'inscription en présentiel ; totaux pour l'organisateur et la logistique.
- **Édition suivante** : copie en brouillon (thèmes, critères, tarifs, capacité), qui repasse par la validation.
- **Lettre d'invitation (visa)** : PDF disponible après paiement, depuis la page de confirmation de la passerelle ; à signer par l'organisateur.
- **Annulation et remboursement simulé** : le participant retrouve son inscription par sa référence (page « Mon inscription »), la consulte et l'annule tant que l'événement n'a pas commencé et qu'il n'est pas pointé. L'inscription annulée n'est plus valable (badge, pointage, vérification et attestation refusés), le montant à rembourser est enregistré (le virement se fait hors plateforme), la place libérée est proposée à la liste d'attente et un e-mail est envoyé.
- **Hébergement en résidence universitaire** : l'organisateur crée des hébergements avec un nombre de places ; le participant payé et en présentiel en réserve un, change ou le libère ; quota respecté même en cas de demandes simultanées ; une annulation libère la place ; export CSV des hébergés.
- **Éditions et clôture** : livre d'actes (versions finales des communications retenues), rapport final (bilans participatif, financier et scientifique), archive ZIP avec empreinte sha256 de chaque fichier, puis dépôt simulé à la BIB et indexation simulée à l'ASJP (dans cet ordre, sans doublon, réservés à l'organisateur).

## Guide de démonstration (inscriptions, paiement, éditions)

Comptes : voir le tableau « Comptes de démonstration » plus haut (`etudiant` pour le parcours participant, `enseignant` ou `dir.labo` pour l'organisateur).

**Parcours participant**

1. `/inscription` : choisir une manifestation, une catégorie et le mode (présentiel ou en ligne, tarif selon la catégorie), cocher le consentement, valider.
2. Paiement sur la passerelle SATIM simulée : toute carte à 16 chiffres est acceptée ; **4000 0000 0000 0002 est refusée**. La page de paiement affiche cette indication de test seulement en mode DEBUG : sur un site déployé, c'est ce guide qui la donne au jury. Aucun numéro de carte n'est conservé.
3. Reçu et badge (PDF avec QR vérifiable) téléchargeables après paiement.
4. `/mon-inscription` (avec la référence) : statut, reçu, badge, réservation d'hébergement, annulation avec remboursement simulé.
5. Manifestation pleine : inscription en liste d'attente, place proposée dès qu'une annulation en libère une.

**Parcours organisateur** (tableaux de bord, colonne « Participants »)

- CSV, liste PDF, feuille d'émargement, pointage (QR du badge).
- Bouton **Éditions** : programme, livre des résumés, listes de participants et émargement ; après l'événement, rapport final, livre d'actes, archive ZIP, dépôts BIB puis ASJP ; création des hébergements et export des hébergés.
- Attestations (participation, évaluateur, comité, bénévole) vérifiables par QR.

**Limites assumées** : paiement par carte CIB uniquement via la passerelle simulée ; remboursement simulé (montant enregistré, versement hors plateforme) ; dépôts BIB et ASJP simulés ; les dépenses réelles ne sont pas saisies dans la plateforme (le bilan financier compare budget prévisionnel et recettes).

## Limites connues

Non réalisé : documentation OpenAPI sur cette branche. Le calendrier et les
salles sont reconstruits (à ajuster dans l'admin). Mock R13 : `/api/r13/rooms/`.

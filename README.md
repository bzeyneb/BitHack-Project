# BitHack 2.0 Project

Our team project for BitHack 2.0 Hackathon.

## Tech Stack

- Frontend: React + JavaScript
- Backend: Python + Django + Django REST Framework
- Database: MySQL 8.3
- Version Control: Git + GitHub

## Project Structure

- `frontend/`: React application
- `backend/`: Django application
- `docs/`: Project documentation

## Prerequisites

Install the following tools:

- Git
- Node.js and npm
- Python 3.13
- MySQL 8.3

## Backend Setup

From the project root:

```bash
py -3.13 -m venv backend/.venv
```

Activate the virtual environment on Windows:

```powershell
.\backend\.venv\Scripts\Activate.ps1
```

Install dependencies:

```bash
pip install -r backend/requirements.txt
```

Create a local `.env` file using `.env.example` as a template, then configure your own MySQL credentials.

Create a MySQL database named `bithack_db`, then run:

```bash
python backend/manage.py migrate
python backend/manage.py createsuperuser
python backend/manage.py runserver
```

Backend API: `http://127.0.0.1:8000/api/`

Django Admin: `http://127.0.0.1:8000/admin/`

## Frontend Setup

Open another terminal from the project root:

```bash
cd frontend
npm install
npm run dev
```

Frontend: `http://localhost:5173/`

## Team

Three members collaborating on BitHack 2.0.

## Modules M4 (Inscriptions, paiement) et M6 (Éditions)

Fonctionnalités : inscription par catégorie (présentiel ou en ligne), paiement CIB simulé idempotent,
reçu et badge PDF avec QR code, pointage (accueil et lien personnel en ligne), attestations vérifiables,
liste d'attente, hébergement en résidence, annulation avec remboursement simulé, listes et documents
officiels (participants, émargement, résumés, livre d'actes, rapport final, archive), archivage BIB puis
ASJP (simulés).

API : `backend/payments_api/openapi.yaml`

### Données et comptes de démo (usage local uniquement)

```bash
python backend/manage.py migrate
python backend/manage.py seed_demo
```

Compte organisateur (A2), lié à l'événement 1 :

```bash
python backend/manage.py shell -c "from django.contrib.auth import get_user_model; from django.contrib.auth.models import Group; from events.models import Event; U=get_user_model(); u,_=U.objects.get_or_create(username='orga_test', defaults={'email':'orga@test.dz'}); u.set_password('Orga2026!Test'); u.is_staff=True; u.save(); u.groups.add(Group.objects.get_or_create(name='A2')[0]); Event.objects.filter(pk=1).update(organizer=u)"
```

Compte accueil (ATS, groupe A3), pour `/pointage` :

```bash
python backend/manage.py shell -c "from django.contrib.auth import get_user_model; from django.contrib.auth.models import Group; from payments_api.models import EventATS; U=get_user_model(); u,_=U.objects.get_or_create(username='accueil_test', defaults={'email':'accueil@test.dz'}); u.set_password('Accueil2026!Test'); u.save(); u.groups.add(Group.objects.get_or_create(name='A3')[0]); EventATS.objects.get_or_create(user=u, event_id=1)"
```

Pages :

- **Inscription** : `/inscription` (public)
- **Mon inscription** : `/mon-inscription/<référence>` (public, lien personnel)
- **Pointage** : `/pointage`, compte `accueil_test` / `Accueil2026!Test`
- **Éditions** : `/editions`, compte `orga_test` / `Orga2026!Test`, après connexion sur `http://localhost:8000/admin/login/`

Carte de test : `4000 0000 0000 0001` acceptée, `4000 0000 0000 0002` refusée (paiement simulé).

### Tests

```bash
python backend/manage.py test payments_api
```

Le serveur Django doit tourner sur `127.0.0.1:8000` : le frontend l'appelle par un proxy Vite (`/api`).
Les e-mails s'affichent dans la console du serveur en développement.

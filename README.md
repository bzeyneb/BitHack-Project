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
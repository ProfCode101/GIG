# TrustGig: System-Design-CSE471 Project

![React](https://img.shields.io/badge/React-20232A?style=flat&logo=react&logoColor=61DAFB)
![TypeScript](https://img.shields.io/badge/TypeScript-007ACC?style=flat&logo=typescript&logoColor=white)
![TailwindCSS](https://img.shields.io/badge/TailwindCSS-06B6D4?style=flat&logo=tailwindcss&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=flat&logo=fastapi&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-316192?style=flat&logo=postgresql&logoColor=white)
![AWS](https://img.shields.io/badge/AWS-232F3E?style=flat&logo=amazonaws&logoColor=white)

[test]

A trust-first marketplace for everyday tasks — cleaning, handyman work, plumbing, dog walking, and more. TrustGig connects verified Clients with verified Gig Workers for local, in-person help.
Built as a **CSE471: System Analysis and Design** course project (Group 02, Section 6, Fall 2025).


<!-- Screenshots: add here after introduction -->
[screenshot to be added later]


---

## Core Features

- **Verified users only** — Email OTP for account activation, with NID and selfie face matching for identity verification.
- **Post & apply** — Clients post gigs with category, description, location, date/time, duration, and fixed budget. Workers browse, filter, and apply (and withdraw before acceptance).
- **Escrow payments** — Client pays upfront; funds release to the worker (minus commission) only after completion is confirmed.
- **In-app chat** — Contact details and exact addresses stay hidden until acceptance.
- **Ratings, reviews & disputes** — Mutual reviews after completion, photo-evidence disputes resolved by admins, plus report/block and account suspension.
- **LLM moderation** — Task descriptions are screened before publication to flag unethical or prohibited requests.

## Tech Stack

| Layer | Technology |
|---|---|
| Frontend | React + TypeScript, TailwindCSS |
| Backend | FastAPI (REST API) |
| Database | PostgreSQL (SQLAlchemy ORM, Alembic migrations) |
| Auth | JWT tokens, password hashing, email OTP |
| Deployment | Docker, AWS |

## Hosting

Deployed on **AWS**. The monorepo contains separate `frontend/` and `backend/` services deployed independently.

- **Frontend:** _TBD_
- **Backend API:** _TBD_
- **API Docs (Swagger):** _TBD_

## Getting Started

### Prerequisites
- Python 3.11+
- Node.js 18+
- PostgreSQL 15+
- Docker (optional)

### Backend

**To run backend, first run commands of Docker and then backend.**

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate          # Linux: source .venv/bin/activate
pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload
```

### Frontend
```bash
cd frontend
npm install
cp .env.example .env            # set VITE_API_URL
npm run dev
```

### Docker (optional)
Runs PostgreSQL, applies migrations (`alembic upgrade head`), then starts the API on http://localhost:8000 (docs at `/docs`).
```bash
cd backend
cp .env.example .env             # first time only: set your own database user/password
docker compose up --build        # add -d to run in the background
docker compose logs -f backend   # follow API logs
docker compose down              # stop (add -v to also delete the database volume)
```
Code changes in `backend/app/` reload automatically. Only `backend/app/` is mounted into the containers: migrations and `requirements.txt` are copied into the image when it is built.
So after adding a migration, pulling `main`, or changing `requirements.txt`, rebuild with `docker compose up -d --build`. This reruns `alembic upgrade head`; `docker compose up migrate` on its own reuses the old image and misses new migrations.
To check which migration your database is on: `docker compose run --rm migrate alembic current`.

### Project Structure
```txt
TrustGig/
├── frontend/     # React + TypeScript + TailwindCSS
├── backend/      # FastAPI + SQLAlchemy + Alembic
└── docker-compose.yml
```

## 🤝Contributing Guide

This is a closed group project. All members must follow these rules.
<br/><br/>
**Before start working on a feature run:**

```bash
git checkout main &&
git pull --ff-only origin main &&
git checkout YOUR_BRANCH &&
git merge main
```

#### Git Workflow
- **Do not push directly to `main`.** Every contributor works on their own branch named after themselves.
- **Branch naming:** create a branch with your name, e.g. `tasnim`, `rabeya`, `abdullah`, `fatin`. Use the same branch for all your work unless told otherwise.
- Pull the latest `main` into your branch before starting work (`git pull origin main`) to avoid merge conflicts.
- Open a Pull Request to `main` when a feature/fix is ready for review.

#### Secrets & Environment
- **Never commit `.env` files.** Only `.env.example` (with placeholder values) belongs in the repo.
- **Never hardcode API keys, JWT secrets, database URLs, or credentials** in source code. Always read from environment variables.
- If you accidentally commit a secret, **rotate it immediately** and tell the team — deleting the commit is not enough (it stays in Git history).
- Keep `.env` in `.gitignore` in both `frontend/` and `backend/`.

#### Code & Dependencies
- **Do not commit `node_modules/`, `.venv/`, `__pycache__/`, build output (`dist/`, `build/`), or `.DS_Store`.** They belong in `.gitignore`.
- Run the app locally before pushing — don't push broken code to shared branches.

#### Database
- **Never edit the database schema by hand.** All schema changes go through Alembic migrations (`alembic revision --autogenerate`), and migrations are committed with the code.
- Don't commit local database dumps or seed data containing real user info.

#### Coordination
- If you change an API endpoint or request/response shape, **update the frontend in the same PR (or coordinate first)** — this is why we use a monorepo.
- Announce any new environment variable in the group chat.

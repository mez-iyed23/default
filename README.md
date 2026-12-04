# R2 Pédagogie — MVP

Projet Django (backend) + React (frontend) pour la gestion pédagogique :
emploi du temps (M1), présences/absences (M2), ressources pédagogiques (M3).

## Démarrage en une commande (local)

```bash
# 1. Cloner et configurer
cp .env.example .env
# renseigner DB_PASSWORD dans .env (ou utiliser DB_ENGINE=sqlite pour un test rapide)

# 2. Backend
cd backend
../.venv/Scripts/python -m pip install -r requirements.txt   # Windows
# python -m pip install -r requirements.txt                 # Linux/macOS
../.venv/Scripts/python manage.py migrate
../.venv/Scripts/python manage.py seed_demo
../.venv/Scripts/python manage.py runserver 127.0.0.1:8000

# 3. Frontend (autre terminal)
cd frontend
npm install
npm run dev    # http://127.0.0.1:5173
```

Avec Docker :

```bash
docker compose up
```

## Comptes de démonstration (mot de passe `demo12345`)

| Rôle | Matricule | Usage |
| --- | --- | --- |
| A1 | ETU-2026-014 | Absence à justifier (Groupe 1, GL301) |
| A1 | ETU-2026-015 | À une absence du seuil d'alerte |
| A1 | ETU-2026-099 | Groupe 2 (GL302) — refus 403 sur GL301 (R-03) |
| A2 | ENS-0042 | Enseignant de GL301 |
| A3 | A3-LOGISTIQUE | Support (lecture seule) |
| N1 | N1-DEPARTEMENT | Gestion EDT, validation des justificatifs |
| N2 | N2-FACULTE | Consultation faculté |
| N3 | N3-RECTORAT | Autorité supérieure |

## Parcours jury (7 minutes)

1. **M1 — Emploi du temps** (`/emploi-du-temps`, rôle N1) : créer une séance,
   démontrer la détection de conflit (409 + ressource), refuser `SALLE-MNT`
   (maintenance, R13), valider puis publier (verrouillage + notifications).
   Basculer la vue Semaine / Semestre sans rechargement.
2. **M2 — Présences** (`/attendance/justifications`, rôle A1) : afficher le taux
   d'absentéisme par module, déposer un justificatif, suivre la timeline.
   Rôle N1 : valider le justificatif. Scénario seuil : enregistrer une absence
   pour ETU-2026-015 → alerte pour A1 et N1 (badge).
3. **M3 — Ressources** (`/resources`, rôle A1 ETU-2026-099) : filtres
   cascading Spécialité → Niveau → Module ; ouvrir `/resources/<id>` d'une
   ressource GL301 → écran `403 Accès refusé`.
4. **Cloche de notifications** (Navbar) : EDT publié, justificatif traité,
   seuil dépassé.

## Vérifications

```bash
cd backend
python manage.py check
python manage.py test
cd ../frontend
npm run build
```

## Documentation

- `docs/architecture/p1-backend.md` — architecture backend
- `docs/api/p1-endpoints.md` — endpoints API
- `docs/database_schema.md` — schéma de base de données (ERD)

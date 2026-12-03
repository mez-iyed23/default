# default
DEFAULT 2.0

---

## Backend P1 — socle partagé (Django + DRF + PostgreSQL)

Le dossier `backend/` contient le socle commun du projet : authentification,
rôles et permissions, structure académique, audit, notifications, intégrations
simulées PROGRES / R13 et circuit de validation partagé.

### Démarrage rapide

```bash
cd backend
python -m pip install -r requirements.txt

cp ../.env.example ../.env          # renseigner DB_PASSWORD + DJANGO_SECRET_KEY
psql -U postgres -f ../scripts/setup_local_db.sql

python manage.py migrate
python manage.py create_top_authority --matricule ADMIN01
python manage.py changepassword ADMIN01
python manage.py runserver 127.0.0.1:8000
```

- Santé : <http://127.0.0.1:8000/api/v1/health/>
- Documentation API : <http://127.0.0.1:8000/api/docs/>

### Tests

```bash
cd backend
python manage.py test
```

Sans PostgreSQL joignable, le socle peut être validé avec le repli explicite :

```bash
DB_ENGINE=sqlite python manage.py test
```

### Applications

| Application | Rôle |
| --- | --- |
| `config/`, `core/` | Réglages, conventions API, erreurs, pagination, santé |
| `authentication/` | Modèle utilisateur (`matricule`, `progres_id`), connexion, comptes |
| `authorization/` | Rôles A1/A2/A3/N1/N2/N3, attributions avec portée, permissions |
| `academic_structure/` | Facultés → départements → parcours → semestres → UE → modules |
| `audit/` | Journal append-only (acteur, action, cible, avant/après) |
| `notifications/` | Notifications in-app, lecture, compteurs |
| `integrations/`, `mocks/` | Clients PROGRES / R13 simulés, journal d'appels, synchronisation |
| `workflows/` | Soumission et validation de demandes |
| `database/` | Diagnostic de connexion |

Documentation détaillée : `docs/architecture/p1-backend.md` (architecture,
décisions, limites) et `docs/api/p1-endpoints.md` (endpoints).

### Hors périmètre P1

Emploi du temps (`schedule/`), assiduité (`attendance/`), ressources
(`resources/`) et interface (`frontend/`) appartiennent aux autres rôles ; le
socle fournit les briques dont ces modules ont besoin.

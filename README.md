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

> **Nouvel appareil (clone/pull) : la base `db.sqlite3` et `.env` ne sont PAS
> versionnés (`.gitignore`)** — chaque appareil doit lancer `migrate` puis
> `seed_demo` une fois, sinon des écrans comme « Vœux et charges » ou le
> compteur QR enseignant paraissent vides/cassés faute de données.
> De plus, le compteur QR (no-show) de `seed_demo` vise un créneau ouvert
> *au moment du seed* : si vous revenez plus tard (minutes/heures après), la
> fenêtre est dépassée et le compteur affiche l'état « absent », pas un
> décompte en direct. Pour un décompte frais à tout moment :
> ```bash
> cd backend
> DB_ENGINE=sqlite python manage.py demo_qr_live
> ```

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

## Application mobile (Capacitor / Android) ? m?me backend & m?me base SQLite

L'app mobile est g?n?r?e depuis `frontend/` (Capacitor) et consomme **la m?me API Django** et **la m?me base de donn?es** (`backend/db.sqlite3`) que le site web : un scan QR, une justification ou une mise ? jour d'emploi du temps est visible imm?diatement des deux c?t?s.

### 1) D?marrer Django sur le r?seau local (partag? web + mobile)

Par d?faut le backend utilise SQLite (`backend/db.sqlite3`). Lancez-le en ?coutant sur toutes les interfaces pour que le t?l?phone/?mulateur y acc?de :

```bash
cd backend
# Windows (PowerShell)
$env:DB_ENGINE="sqlite"; $env:DJANGO_DEBUG="True"; python manage.py migrate
$env:DB_ENGINE="sqlite"; $env:DJANGO_DEBUG="True"; python manage.py seed_demo
$env:DB_ENGINE="sqlite"; $env:DJANGO_DEBUG="True"; python manage.py runserver 0.0.0.0:8000

# Linux/macOS
DB_ENGINE=sqlite DJANGO_DEBUG=True python manage.py migrate
DB_ENGINE=sqlite DJANGO_DEBUG=True python manage.py seed_demo
DB_ENGINE=sqlite DJANGO_DEBUG=True python manage.py runserver 0.0.0.0:8000
```

Le site web reste accessible sur `http://127.0.0.1:5173` (ou `http://localhost:5173`) et utilise la m?me API/DB.

### 2) Construire / synchroniser l'app Android

```bash
cd frontend
npm install
npm run build
npx cap sync android
# puis ouvrir Android Studio pour g?n?rer l'APK :
npx cap open android
```

Raccourci : `npm run mobile:build` (= build + `cap sync android`).

Configuration Capacitor : `frontend/capacitor.config.json` (`appId: dz.univ.pui.r2pedagogie`, `androidScheme: http`, `cleartext: true`) pour autoriser l'API HTTP locale.

### 3) Configurer l'adresse du serveur sur le t?l?phone

Sur l'?cran de connexion mobile, ouvrez **? Configurer le serveur API (IP:Port) ?** et saisissez l'adresse du PC qui ex?cute Django :

- ?mulateur Android : `http://10.0.2.2:8000`
- T?l?phone r?el (m?me Wi-Fi que le PC) : `http://<IP_LOCALE_DU_PC>:8000` (ex. `http://192.168.1.15:8000`)

L'URL est enregistr?e localement (localStorage) et utilis?e pour toutes les requ?tes (Token DRF).

### 4) Tester la synchro temps r?el QR (t?l?phone ? web)

1. D?marrer Django sur `0.0.0.0:8000` (?tape 1) et le frontend web (`npm run dev`).
2. Sur le **web**, se connecter en enseignant `ENS-0042` / `demo12345`, ouvrir **Pr?sences ? G?n?rer un QR**, d?marrer le QR d'une s?ance.
3. Sur le **t?l?phone** (app mobile), configurer l'IP du serveur, se connecter en ?tudiant `ETU-2026-014` / `demo12345`, appuyer sur **Scanner QR Pr?sence** et scanner le QR affich? sur le web.
4. Le pointage est enregistr? dans la base partag?e : la liste ? Pr?sences en temps r?el ? c?t? web affiche l'?tudiant **Pr?sent** imm?diatement (rafra?chissement auto), et les compteurs/absences se mettent ? jour.

Comptes utiles : ?tudiant `ETU-2026-014` / `demo12345`, enseignant `ENS-0042` / `demo12345`.

> Remarque : le scan QR utilise la cam?ra arri?re (html5-qrcode / WebView) avec retour haptique ; une saisie manuelle du jeton est disponible en secours (?mulateur sans cam?ra).

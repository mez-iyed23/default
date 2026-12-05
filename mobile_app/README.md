# R2 Pédagogie — application mobile (Flutter)

Application Android Flutter connectée au backend Django du projet
(`/api/v1/`) : connexion par matricule, emploi du temps, scan des QR de
présence, absences, feuilles de présence et notifications.

Les données affichées sont celles de la base partagée : une présence scannée
sur le téléphone apparaît immédiatement dans l'application web, et inversement.

## Prérequis

- Flutter 3.22+ (Dart 3.4+) et le SDK Android
- Python 3.11+ pour le backend (déjà installé dans le dépôt)

> Le code Dart de ce dossier a été écrit sans SDK Flutter disponible sur la
> machine de développement : `flutter pub get`, `flutter analyze` et
> `flutter build apk` n'ont pas été exécutés. Le dossier `android/` est fourni
> à la main (manifeste, Gradle, thème). Si le wrapper Gradle ou les icônes
> manquent, exécuter une fois :
>
> ```bash
> cd mobile_app
> flutter create . --org dz.univ.pui --project-name r2_mobile --platforms=android
> ```
>
> Cette commande complète uniquement les fichiers de plateforme manquants et
> conserve `lib/`, `pubspec.yaml` et le manifeste.

## Démarrage

```bash
cd mobile_app
flutter pub get
flutter run
```

### 1. Lancer le backend sur le réseau local

```bash
cd backend
python manage.py runserver 0.0.0.0:8000
```

En `DEBUG=True`, `backend/config/settings.py` autorise déjà :

- `ALLOWED_HOSTS = ["*"]` (émulateur, téléphone, machine hôte) ;
- `CORS_ALLOW_ALL_ORIGINS = True` (jetons DRF dans l'en-tête `Authorization`).

Hors `DEBUG`, ces deux valeurs reviennent aux listes explicites
(`DJANGO_ALLOWED_HOSTS`, `CORS_ALLOWED_ORIGINS`).

### 2. Adresse du serveur dans l'application

L'adresse est modifiable à la connexion (bouton **Serveur**) et dans
**Réglages**, puis conservée localement :

| Cible | Adresse |
| --- | --- |
| Émulateur Android | `http://10.0.2.2:8000` (valeur par défaut) |
| Téléphone réel (même Wi-Fi) | `http://<IP_LAN_du_PC>:8000` |
| Appareil physique via USB | `adb reverse tcp:8000 tcp:8000` puis `http://127.0.0.1:8000` |

Le trafic HTTP en clair est autorisé par `android:usesCleartextTraffic="true"`.

## Rôles et écrans

| Rôle | Écrans |
| --- | --- |
| `A1` étudiant | Emploi du temps, Scan QR, Absences, Notifications |
| `A2` enseignant | Emploi du temps, Feuilles (QR live + présences), Notifications |
| `N1` / `N2` / `N3` | Emploi du temps (annulation de séance), Feuilles, Notifications |

L'annulation d'une séance est réservée aux rôles de pilotage, conformément à
`POST /api/v1/schedule/sessions/{id}/cancel/` (`N1`, `N2`, `N3`).

## Endpoints utilisés

| Fonction | Requête |
| --- | --- |
| Connexion | `POST /api/v1/auth/login/` `{matricule, password}` → `{token, user}` |
| Profil, rôles, permissions | `GET /api/v1/auth/me/` |
| Déconnexion | `POST /api/v1/auth/logout/` |
| Emploi du temps | `GET /api/v1/schedule/timetable/week/?date=YYYY-MM-DD` |
| Annulation de séance | `POST /api/v1/schedule/sessions/{id}/cancel/` `{reason}` |
| Absences de l'étudiant | `GET /api/v1/attendance/me/absences/` |
| Scan QR | `POST /api/v1/attendance/qr/scan/` `{token}` |
| Feuilles de présence | `GET /api/v1/attendance/sessions/` |
| Démarrer le QR | `POST /api/v1/attendance/sessions/{id}/qr/start/` |
| État du QR (rotation 10 s) | `GET /api/v1/attendance/sessions/{id}/qr/` |
| Fermer le QR | `POST /api/v1/attendance/sessions/{id}/qr/close/` |
| Notifications | `GET /api/v1/notifications/` |
| Non-lues | `GET /api/v1/notifications/unread-count/` |
| Marquer lue | `POST /api/v1/notifications/{id}/read/` |
| Tout marquer lu | `POST /api/v1/notifications/read-all/` |
| Sonde serveur | `GET /api/v1/health/` |

Authentification : en-tête `Authorization: Token <clé>` (jeton DRF renvoyé par
la connexion). Les erreurs suivent l'enveloppe
`{"error": {"code", "message", "details", "request_id"}}`.

## Structure

```
lib/
  main.dart              point d'entrée, thème, bascule connexion/accueil
  app_state.dart         session, client HTTP, compteur de non-lues
  core/                  client API, exceptions, stockage local, portée d'état
  models/                séances, absences, notifications, feuilles, QR
  services/              appels DRF par domaine
  screens/               connexion, coquille de navigation, emploi du temps,
                         scan, absences, feuilles, QR live, notifications,
                         réglages
  widgets/               carte de séance, état vide, erreur avec réessai
  utils/                 lecture JSON défensive, dates en français
```

## Vérifications effectuées

- Contrats d'API relus dans `backend/` (URLs, vues, serializers, permissions).
- Backend : `python manage.py check` (voir la sortie dans le commit).
- Application Flutter : **non compilée** — aucun SDK Flutter, Dart, Java ou
  Android n'est installé sur cette machine.

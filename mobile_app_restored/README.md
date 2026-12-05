# R2 Pédagogie — application mobile (Flutter)

Application Android Flutter connectée au backend Django du projet
(`/api/v1/`) : connexion par matricule, emploi du temps, scan des QR de
présence, absences, feuilles de présence et notifications.

Les données affichées sont celles de la base partagée : une présence scannée
sur le téléphone apparaît immédiatement dans l'application web, et inversement.

## Prérequis

- Flutter 3.22+ (Dart 3.4+) et le SDK Android
- Python 3.11+ pour le backend (déjà installé dans le dépôt)

## Démarrage

```bash
cd mobile_app
flutter pub get
flutter run
```

## Langues

L'interface est disponible en anglais, français et arabe (avec affichage RTL).
L'anglais est la langue initiale des nouvelles installations. Le sélecteur est
accessible à la connexion et dans les réglages du compte; le choix est conservé
localement. Les noms et contenus fournis par le serveur restent dans leur
langue d'origine.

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
| `A1` étudiant | Emploi du temps, Scan QR, Notes publiées, Examens EMD, Absences, Ressources, Notifications |
| `A2` enseignant | Emploi du temps, Feuilles (QR live + présences), Annonces, Demandes d'absence et de modification, Notifications |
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
| Compteurs d'absences de l'étudiant | `GET /api/v1/presences/counters/` |
| Scan QR | `POST /api/v1/presences/qr/scan/` `{token}` |
| Notes publiées de l'étudiant | `GET /api/v1/assessments/grades/mine/` |
| Examens EMD publiés de l'étudiant | `GET /api/v1/assessments/exams/mine/` |
| Ressources des modules inscrits | `GET /api/v1/resources/mine/` |
| Télécharger une version de ressource | `GET /api/v1/resources/{id}/versions/{version}/download/` |
| Feuilles de présence | `GET /api/v1/attendance/sessions/` |
| Démarrer le QR | `POST /api/v1/attendance/sessions/{id}/qr/start/` |
| État du QR (rotation 10 s) | `GET /api/v1/attendance/sessions/{id}/qr/` |
| Fermer le QR | `POST /api/v1/attendance/sessions/{id}/qr/close/` |
| Notifications | `GET /api/v1/notifications/` |
| Non-lues | `GET /api/v1/notifications/unread-count/` |
| Marquer lue | `POST /api/v1/notifications/{id}/read/` |
| Tout marquer lu | `POST /api/v1/notifications/read-all/` |
| Profil enseignant et séances | `GET /api/v1/mobile/professor/schedule/` |
| Alertes de saisie d'appel | `GET /api/v1/mobile/professor/rollcall-deadlines/` |
| Ouvrir le QR d'une séance | `POST /api/v1/mobile/professor/sessions/{schedule_id}/qr/start/` |
| Lire / mettre à jour l'appel | `GET` / `POST /api/v1/mobile/professor/sessions/{schedule_id}/roll-call/` |
| Historique des feuilles enseignant | `GET /api/v1/mobile/professor/attendance/history/` |
| Annonce ciblée aux étudiants inscrits | `POST /api/v1/mobile/professor/announcements/` |
| Demande de rattrapage / changement de salle | `POST /api/v1/mobile/professor/schedule-requests/` |
| Déclaration d'absence enseignant | `POST /api/v1/mobile/professor/absence-declarations/` |
| Sonde serveur | `GET /api/v1/health/` |

Les identifiants `schedule_id` du portail enseignant sont des séances d'emploi
du temps; le serveur les associe aux feuilles d'appel avant d'ouvrir le QR.
La réponse QR contient `token`, `expires_in` et `rotation_seconds`; le client
rafraîchit le code selon son expiration réelle.
Les annonces sont restreintes aux inscriptions actives du parcours/groupe.
Les modifications de séances publiées sont appliquées uniquement après
validation dans le workflow pédagogique.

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

Le logo de l'Université Badji Mokhtar est affiché sur l'écran de connexion et
dans les barres principales étudiant/enseignant. Les icônes Android adaptatives
sont sous `android/app/src/main/res/`; l'icône 512 × 512 pour la fiche Play
Store est `store/play_store_icon.png`.

## Vérifications effectuées

- Contrats d'API relus dans `backend/` (URLs, vues, serializers, permissions).
- `flutter analyze` : aucune erreur ni avertissement.
- Build debug installé sur un téléphone Android API 36 et connexion testée avec
  un compte étudiant A1 de démonstration.
- Emploi du temps, compteurs d'absences et notifications testés. L'aperçu caméra
  QR s'ouvre; le scan d'une présence nécessite un QR actif côté enseignant.
- Un fichier de ressource a été téléchargé sur le téléphone avec le jeton
  authentifié; l'application confie son ouverture à un lecteur Android compatible.
- Les données de notes et les examens EMD sont gérés par le personnel dans
  Django admin; les étudiants voient uniquement leurs notes et les examens
  publiés de leur cohorte.

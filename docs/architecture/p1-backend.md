# Socle backend P1 — architecture et exploitation

Document de référence du socle partagé : authentification, autorisation,
structure académique, audit, notifications, intégrations simulées et workflows.
Il décrit ce qui est implémenté, comment l'installer, et ce qui reste hors
périmètre.

## 1. Périmètre

**Inclus (P1)**

| Domaine | Application Django |
| --- | --- |
| Fondation projet, réglages, conventions API | `config/`, `core/` |
| Identité, authentification, comptes | `authentication/` |
| Rôles, permissions, portées | `authorization/` |
| Facultés → départements → parcours → modules, inscriptions, affectations | `academic_structure/` |
| Journal d'audit append-only | `audit/` |
| Notifications in-app | `notifications/` |
| Clients PROGRES / R13 simulés, journal d'appels, synchronisation | `integrations/`, `mocks/` |
| Circuit de validation partagé | `workflows/` |
| Diagnostic base de données | `database/` |

**Exclu (autres rôles)** : emploi du temps, assiduité, ressources pédagogiques,
interface front. Ces modules consomment le socle mais ne sont pas implémentés ici.

## 2. Décisions d'architecture

1. **Modèle utilisateur personnalisé dès maintenant.**
   `AUTH_USER_MODEL = "authentication.User"` est posé avant la première
   migration : le coût d'un changement ultérieur serait prohibitif. Le modèle
   porte l'identité (`matricule`, `progres_id`), jamais les rôles.

2. **Rôles dans une table dédiée, avec portée.**
   Un utilisateur cumule plusieurs `UserRole`. Une attribution peut être
   globale, ou limitée à une faculté / un département / un parcours. Un rôle
   N1 ne donne donc pas accès à tous les départements.

3. **L'autorité supérieure est unique : N3.**
   `assign_role` et `revoke_role` refusent tout acteur qui n'a pas N3 (ou qui
   n'est pas superutilisateur). Un acteur `None` correspond uniquement à un
   traitement système explicite (provisionnement, commande de gestion, fixture).

4. **Aucune identification par libellé.**
   Les étudiants sont reconnus par `progres_id`, les modules par
   `(unité d'enseignement, code)`. Deux modules homonymes dans deux parcours
   restent deux entités distinctes ; leur code public est `parcours-UE-module`.

5. **Audit immuable.**
   `AuditEvent` refuse `save()` après création, `delete()` et les écritures de
   masse (`update`/`delete` de queryset). L'admin Django et l'API sont en
   lecture seule. Les valeurs sensibles sont masquées avant stockage.

6. **Intégrations derrière un transport.**
   `BaseIntegrationClient` gère validation, tentatives, latence, journal et
   erreurs. `MockTransport` appelle `backend/mocks` ; `HttpTransport` existe
   pour un futur service réel. Aucun justificatif n'est inventé : PROGRES et R13
   sont **simulés**, sans identifiants réels.

7. **Erreurs et pagination uniformes.**
   Toute erreur API suit `{"error": {code, message, details, request_id}}`.
   Toute liste est paginée (20 par défaut, 100 maximum).

8. **Pas d'infrastructure inutile pour un prototype.**
   Pas de Celery, pas de broker, pas de Docker : PostgreSQL local et appels
   synchrones. `django-cors-headers`, `drf-spectacular` et
   `rest_framework.authtoken` étaient déjà présents ou intégrés à DRF.

## 3. Modèle de données (vue d'ensemble)

```
User (matricule, progres_id)
 └── UserRole ──> Role (A1, A2, A3, N1, N2, N3)
        └── portée : Faculty | Department | Program

Faculty ──< Department ──< Program ──< Semester ──< TeachingUnit ──< Module
                             │                          │
                             ├──< StudentEnrollment <───┘ (étudiant + année)
                             └──< TeachingAssignment (enseignant + module + année)

AuditEvent        (append-only, acteur, action, cible, avant/après, request_id)
Notification      (destinataire, catégorie, niveau, lu/non lu, dedup_key)
IntegrationLog    (fournisseur, opération, statut, latence, payloads masqués)
WorkflowRequest   (type, statut, soumis par, décidé par, motif)
```

Contraintes notables : unicité `(departement, code)` pour un parcours,
`(parcours, année, numéro)` pour un semestre, `(étudiant, parcours, année)` pour
une inscription, `(enseignant, module, année)` pour une affectation, et une
seule attribution globale par `(utilisateur, rôle)`.

## 4. Installation

Prérequis : Python 3.10+ (validé sur 3.14), PostgreSQL 14+ (validé sur 18).

```bash
cd backend
python -m pip install -r requirements.txt
cp ../.env.example ../.env    # puis renseigner DB_PASSWORD et DJANGO_SECRET_KEY
```

### Base de données

Avec un superutilisateur PostgreSQL :

```bash
psql -U postgres -f ../scripts/setup_local_db.sql
```

Puis, dans `.env` : `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT`.

### Migrations et démarrage

```bash
python manage.py migrate
python manage.py seed_roles                  # idempotent (déjà fait par migration)
python manage.py create_top_authority --matricule ADMIN01
python manage.py changepassword ADMIN01      # définir le mot de passe
python manage.py seed_reference_data         # optionnel : structure de démo
python manage.py runserver 127.0.0.1:8000
```

- Santé : <http://127.0.0.1:8000/api/v1/health/>
- Documentation : <http://127.0.0.1:8000/api/docs/>
- Schéma OpenAPI : `/api/schema/`

### Tests

```bash
cd backend
python manage.py test
```

Les tests utilisent la base configurée. Sans PostgreSQL joignable, on peut
valider le socle en mode SQLite (repli explicite, jamais par défaut) :

```bash
DB_ENGINE=sqlite python manage.py test
```

## 5. Variables d'environnement

Toutes sont documentées dans `.env.example`. Aucune valeur secrète n'est
présente dans le dépôt. `DJANGO_SECRET_KEY` est obligatoire dès que
`DJANGO_DEBUG=False`. `INTEGRATIONS_MODE=mock` est la valeur par défaut.

## 6. Hypothèses et limites

- **PROGRES et R13 sont simulés.** Aucune connexion réelle, aucun identifiant
  réel. Le contrat R13 est volontairement générique (`events.push`) tant que
  les opérations métier ne sont pas confirmées.
- **Les comptes provisionnés n'ont pas de mot de passe utilisable.** Ils doivent
  passer par une réinitialisation (`changepassword` ou futur endpoint dédié).
- **L'immuabilité de l'audit est applicative.** En production, ajouter un rôle
  PostgreSQL restreint et des déclencheurs SQL interdisant `UPDATE`/`DELETE`.
- **Le périmètre des rôles est déclaratif.** Les vues filtrent les objets
  (`enrollments`, `teaching-assignments`, `role-grants`) ; les modules métier
  devront appliquer la même règle via `authorization.services`.
- **Aucune révocation globale de jeton.** Le changement de mot de passe
  n'invalide que les jetons de l'utilisateur concerné.
- **SQLite n'est qu'un repli de validation.** Le projet cible PostgreSQL ; les
  contraintes partielles et index ont été vérifiés sur les deux moteurs, mais
  la base de référence reste PostgreSQL.

## 7. Comment les autres modules consomment le socle

```python
from authorization.permissions import RoleBasedAccess
from authorization.services import has_any_role
from audit.services import log_event, snapshot
from notifications.services import notify

class SeanceViewSet(viewsets.ModelViewSet):
    permission_classes = [RoleBasedAccess]
    read_roles = ("A2", "N1", "N2", "N3")
    write_roles = ("A2", "N1", "N2", "N3")
```

Règles à respecter : ne jamais tester un rôle en dur dans un module métier,
toujours passer par `has_any_role` / `RoleBasedAccess`, écrire un événement
d'audit pour toute action sensible, et notifier via `notifications.services`.

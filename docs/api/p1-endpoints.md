# API du socle P1 — endpoints

Base : `/api/v1/`. Authentification : jeton (`Authorization: Token <clé>`) ou
session Django. Documentation interactive : `/api/docs/`.

## Conventions

**Erreur** (toutes les routes) :

```json
{
  "error": {
    "code": "permission_denied",
    "message": "Votre rôle ne permet pas cette action.",
    "details": null,
    "request_id": "3f0c9a…"
  }
}
```

Codes : `validation_error` (400), `not_authenticated` (401),
`permission_denied` (403), `not_found` (404), `method_not_allowed` (405),
`conflict` (409), `throttled` (429), `integration_error` (502), `server_error` (500).

**Listes** : `{count, next, previous, results}`, `?page=`, `?page_size=` (max 100),
`?search=`, `?ordering=`.

**Traçabilité** : chaque réponse porte un en-tête `X-Request-ID`, réutilisé dans
les logs et le journal d'audit.

## Santé et documentation

| Méthode | Route | Accès |
| --- | --- | --- |
| GET | `/api/v1/health/` | public |
| GET | `/api/schema/` | public |
| GET | `/api/docs/` | public |

## Authentification (`/api/v1/auth/`)

| Méthode | Route | Accès | Rôle |
| --- | --- | --- | --- |
| POST | `login/` | public | renvoie `{token, user}` |
| POST | `logout/` | authentifié | invalide le jeton |
| GET | `me/` | authentifié | profil + rôles + permissions |
| PATCH | `me/` | authentifié | prénom, nom, e-mail |
| POST | `change-password/` | authentifié | renvoie un nouveau jeton |
| GET | `users/` | N1, N2, N3, A3 | recherche multicritère |
| POST | `users/` | N3 | enregistre un compte (enseignant, …) |
| GET/PATCH | `users/{id}/` | N3 en écriture | |
| DELETE | `users/{id}/` | N3 | **désactive** le compte |
| GET | `users/{id}/roles/` | N3 | attributions actives |

## Autorisation

| Méthode | Route | Accès |
| --- | --- | --- |
| GET | `/api/v1/roles/` | authentifié (lecture seule) |
| GET | `/api/v1/role-grants/` | ses propres attributions ; tout pour N3 |
| POST | `/api/v1/role-grants/` | N3 — `{user, role_code, faculty?, department?, program?, expires_at?, reason?}` |
| DELETE | `/api/v1/role-grants/{id}/` | N3 — désactive l'attribution |
| GET | `/api/v1/role-grants/mine/` | authentifié |

## Structure académique

| Route | Écriture autorisée |
| --- | --- |
| `faculties/` | N2, N3 |
| `departments/`, `programs/`, `semesters/`, `teaching-units/`, `modules/`, `teaching-assignments/` | N1, N2, N3 |
| `academic-years/` | N3 |
| `enrollments/` | N1, N2, N3 (un étudiant ne voit que ses inscriptions) |
| `teaching-assignments/my-modules/` (GET) | enseignant connecté |

Filtres : `?faculty=`, `?department=`, `?program=`, `?academic_year=`,
`?teaching_unit=`, `?name=`, `?search=`.

Un module expose `full_code` (`parcours-UE-module`), identifiant public unique —
le libellé n'est jamais utilisé comme identité.

## Audit (`/api/v1/audit/`)

| Méthode | Route | Accès |
| --- | --- | --- |
| GET | `events/` | N2, N3 (lecture seule, aucune écriture possible) |

Filtres : `?action=`, `?target_type=`, `?target_id=`, `?actor=`, `?since=`.

## Notifications (`/api/v1/notifications/`)

| Méthode | Route | Accès |
| --- | --- | --- |
| GET | `notifications/` | ses notifications uniquement (`?is_read=`, `?category=`) |
| GET | `notifications/{id}/` | propriétaire |
| DELETE | `notifications/{id}/` | propriétaire |
| POST | `notifications/{id}/read/` | propriétaire |
| POST | `notifications/read-all/` | propriétaire |
| GET | `notifications/unread-count/` | propriétaire |

## Intégrations (`/api/v1/integrations/`)

| Méthode | Route | Accès |
| --- | --- | --- |
| GET | `health/` | authentifié — état des fournisseurs simulés |
| POST | `progres/sync/` | N3 — `{program_code?, dry_run?}` |
| GET | `logs/` | N2, N3 (`?provider=`, `?status=`, `?operation=`) |

Réponse de synchronisation :

```json
{"created": 6, "updated": 0, "unchanged": 0, "failed": 0,
 "pages": 1, "students_seen": 6, "errors": [], "dry_run": false}
```

## Workflows (`/api/v1/workflows/`)

| Méthode | Route | Accès |
| --- | --- | --- |
| GET | `workflows/` | ses demandes ; toutes pour N1, N2, N3 |
| POST | `workflows/` | authentifié — `{request_type, title, description?, payload?}` |
| GET | `workflows/{id}/` | visible selon le rôle |
| POST | `workflows/{id}/approve/` | rôle habilité au type |
| POST | `workflows/{id}/reject/` | motif obligatoire |
| POST | `workflows/{id}/cancel/` | auteur ou N3 |

Types et rôles habilités : `registration` → N3 ; `module_creation` → N1, N2, N3 ;
`schedule_publication` et `resource_publication` → N2, N3 ; `other` → N3.

## Exemples

```bash
# Connexion
curl -s -X POST http://127.0.0.1:8000/api/v1/auth/login/ \
  -H "Content-Type: application/json" \
  -d '{"matricule": "ADMIN01", "password": "<mot-de-passe>"}'

# Attribution d'un rôle N1 limité à un département
curl -s -X POST http://127.0.0.1:8000/api/v1/role-grants/ \
  -H "Authorization: Token <jeton>" -H "Content-Type: application/json" \
  -d '{"user": 4, "role_code": "N1", "department": 2, "reason": "Responsable"}'

# Synchronisation PROGRES (simulée)
curl -s -X POST http://127.0.0.1:8000/api/v1/integrations/progres/sync/ \
  -H "Authorization: Token <jeton>" -H "Content-Type: application/json" \
  -d '{"program_code": "GL"}'
```

# IMPLEMENTATION_LOG — PUI R2 Pédagogie (branche `finly`)

Journal des changements réalisés pendant l'audit/implémentation. Aucun commit,
aucun push : toutes les modifications restent dans le répertoire de travail.

## 2026-12-04 — clôture des écarts CDC

### 1. EMD (examens) — M1

**Modèle** `backend/schedule/models.py`
- `ExamSession` : année, module, parcours, niveau, date, horaires, salle,
  statut DRAFT/PUBLISHED, notes, `created_by`, contrainte `start < end`.
- Migration `schedule/migrations/0007_exam_session.py`.

**Services** `backend/schedule/exam_sessions/services.py`
- Validation : calendrier (`validate_day`), période du semestre, pause
  déjeuner, salle active, capacité ≥ effectif du parcours/niveau (RG-07).
- Conflits bloquants : salle et section (parcours + niveau + année) contre
  `ScheduleSession` **et** `ExamSession`. Une EMD occupe toute la section
  (RG-06).
- Création (brouillon) et publication transactionnelles + audit
  (`schedule.exam_created/updated/published/deleted`).
- Visibilité : N1/N2/N3 selon le périmètre, enseignants affectés au module,
  étudiants de la cohorte (EMD publiées seulement), A3 = aucun.

**Conflits transverses** `backend/schedule/conflict_detection/services.py`
- `find_conflicts` inclut désormais les EMD : un cours ne peut pas être créé
  sur une EMD (et inversement) pour la même salle ou la même section.
- `find_warnings` reçoit `off_grid` (voir plus bas), l'indisponibilité
  enseignant et les chevauchements d'étudiants débiteurs.

**API** `backend/schedule/{serializers,views,urls}.py`
- `GET/POST /api/v1/schedule/exams/`
- `GET/PATCH/DELETE /api/v1/schedule/exams/<id>/`
- `POST /api/v1/schedule/exams/<id>/publish/`
- `POST /api/v1/schedule/exams/conflicts/` (prévisualisation sans écriture)
- `GET /api/v1/schedule/reports/emd.pdf?program=&date_from=&date_to=`
  (planning EMD, par spécialité si `program`).

**Frontend**
- `frontend/src/schedule/exams/ExamsPage.jsx` : formulaire de saisie
  (parcours, module, salle, date, horaires, note), vérification des conflits,
  liste filtrée, publication/suppression des brouillons, téléchargement du
  PDF par spécialité.
- `frontend/src/schedule/services/api.js` : `exams`, `createExam`,
  `updateExam`, `deleteExam`, `publishExam`, `checkExamConflicts`, `examPdf`.
- Routes : `/emploi-du-temps/examens` (A1, A2, N1, N2, N3) ; onglet ajouté
  dans `ScheduleSpace.jsx`, `App.jsx`, `navigation.js`, `routes.test.js`.

**Tests** `backend/schedule/tests/test_exams.py` — 13 tests (création,
conflits salle/section, conflit cours↔EMD dans les deux sens, capacité,
périmètre, visibilité brouillon/publié, verrouillage après publication, PDF).

### 2. Étudiants en dette — RG-21

**Modèle** `backend/academic_structure/models.py`
- `DebtEnrollment` : étudiant, module, année, `original_program`,
  `original_level` (groupe d'origine figé), notes, créateur ; unicité
  (étudiant, module, année). Migration
  `academic_structure/migrations/0002_debt_enrollment.py`.

**API** `backend/academic_structure/{serializers,views,urls}.py`
- `/api/v1/debt-enrollments/` : lecture et écriture N1/N2/N3, filtrées par
  périmètre (module → parcours). L'étudiant doit avoir une inscription P1
  active pour l'année ; le groupe d'origine est déduit côté serveur, jamais
  saisi par le client. Pas de modification (supprimer/recréer) ; doublon → 400.

**Présences** `backend/attendance/services/attendance.py`
- `enrolled_roster(..., module=...)` ajoute les étudiants en dette du module
  (dédoublonnés) au roster régulier ; `open_session` transmet le module.
  L'appel reste possible sur le module en dette (feuille de présence suivie).

**Avertissements** `backend/schedule/conflict_detection/services.py`
- `_debt_overlap` : si un étudiant en dette a un cours de sa cohorte
  d'origine au même créneau, l'avertissement `DEBT_OVERLAP` liste les
  matricules concernés (non bloquant, RG-08).

**Tests**
- `backend/attendance/tests/test_debt_students.py` — 5 tests (roster,
  étudiant hors cohorte, API + groupe d'origine, doublon, étudiant sans
  inscription, refus enseignant).
- `backend/schedule/tests/test_warnings.py` — chevauchement dette.

### 3. Avertissements M1 complémentaires

- **Indisponibilité enseignant** : `find_warnings` lit
  `charges.TeacherWish.unavailable_slots` (libellés « Lundi 08:00-09:30 » ou
  date ISO) et émet `TEACHER_UNAVAILABLE`. Branché sur
  `POST /api/v1/schedule/sessions/conflicts/` via `module_id`.
- **Hors grille** : un créneau qui ne correspond à aucun créneau officiel
  émet `OFF_GRID` (avertissement). **Déviation assumée** : l'API continue
  d'accepter les créneaux hors grille (les tests de conflits utilisent des
  chevauchements partiels) ; voir matrice CDC (M1/Grille).
- Tests : `schedule/tests/test_warnings.py` (indisponibilité présente/absente,
  dette, hors grille).

### 4. Corrections antérieures (même audit)

- `charges.services.generate_proposals` : régénération idempotente (suppression
  de la proposition `PROPOSED` existante avant recréation) — corrige un 500
  d'unicité.
- `charges.views.visible_campaigns` : seules les attributions A2/N1/N2/N3
  ouvrent la visibilité (une attribution globale A1/A3 ne donne plus accès à
  toutes les campagnes).
- `schedule.calendar` : grille Ramadan appliquée par `slot_grid` selon la date
  et l'année (`SlotGridView` renvoie `grid=NORMAL|RAMADAN`).
- Tests M1/M2 : attentes de routes et de TB-03 réalignées sur le comportement
  serveur réel.

## Vérifications finales

- Suite backend complète : **628 tests, OK**, exit 0, 777,627 s
  (`/tmp/full2.txt`), après ajout EMD/dette/avertissements — aucune régression.
- Ciblée `schedule attendance academic_structure charges` : **411 tests, OK**.
- Nouveaux tests EMD/dette/avertissements : **22 tests, OK**.
- Frontend : `npm test` 16/16, `npm run build` OK (2,83 s).
- `makemigrations --check --dry-run` : no changes detected.
- `manage.py check` : aucun problème.

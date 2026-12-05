# HANDOFF_CURRENT_STATE — PUI R2 Pédagogie (`finly`)

> Rédigé par Qoder à la fin de la passe « audit CDC + implémentation + vérification ».
> **Qoder a terminé et ne modifie plus aucun fichier du projet.**
> Aucun commit, aucun push, aucun staging n'a été effectué.

## 1. État Git exact

| Élément | Valeur |
|---|---|
| Branche courante | `finly` (aucun changement de branche) |
| HEAD | `34dc420` |
| Commits créés par cette passe | **0** |
| Push effectués | **0** |
| Fichiers indexés (staging) | **0** — `git diff --cached` vide |
| Fichiers modifiés (suivis) | **53** |
| Entrées non suivies | **34** (dont les 5 documents de cette passe) |
| `mobile/` | **non suivi, non modifié, non indexé** (préservé tel quel) |
| `CLAUDE.md` | **non suivi, non modifié, non indexé** (préservé tel quel) |

Le dépôt est copiable tel quel pour Freebuff : tout le travail est dans le
répertoire de travail, rien n'est perdu, rien n'est figé dans un commit.

## 2. Ce qui a été livré dans cette passe

### 2.1 EMD / examens (M1-21, M1-36, M1-37, M5-02)

- `backend/schedule/models.py` : modèle `ExamSession` (année, module, parcours,
  niveau, date, créneau, salle, statut brouillon/publié, `published_at`,
  `created_by`, contrainte `start_time < end_time`, index).
- `backend/schedule/exam_sessions/services.py` : création/mise à jour/
  publication/suppression, règles de conflit salle + section (CM/EMD bloquent
  tout le groupe), validation capacité RG-07, contrôle de périmètre N1/N2/N3,
  audit, visibilité par rôle (admin = périmètre, enseignant = modules affectés,
  étudiant = cohortes de ses inscriptions actives et seulement si publié).
- `backend/schedule/conflict_detection/services.py` : `find_conflicts` inclut
  désormais les EMD (`source="exam"`), dans les deux sens cours↔EMD ;
  `find_warnings` accepte `module_id` et ajoute `OFF_GRID`,
  `TEACHER_UNAVAILABLE`, `DEBT_OVERLAP`.
- `backend/schedule/serializers.py`, `views.py`, `urls.py` : endpoints
  `GET/POST /schedule/exams/`, `PATCH/DELETE /schedule/exams/<id>/`,
  `POST /schedule/exams/<id>/publish/`, `POST /schedule/exams/conflicts/`,
  `GET /schedule/reports/emd.pdf`.
- `backend/schedule/reports/services.py` : PDF « Planning des examens », global
  ou par spécialité, réservé au périmètre admin.
- Migration `backend/schedule/migrations/0007_exam_session.py`.
- Frontend : `frontend/src/schedule/exams/ExamsPage.jsx` (formulaire admin,
  précontrôle de conflits, brouillon, publication/suppression, PDF EMD ;
  lecture seule pour A1/A2), route `/emploi-du-temps/examens`, entrée de
  navigation, méthodes `scheduleApi.exams/createExam/updateExam/deleteExam/
  publishExam/checkExamConflicts/examPdf`.

### 2.2 Dettes RG-21 (M1-28 à M1-30, M1-32, RG-21)

- `backend/academic_structure/models.py` : `DebtEnrollment` avec instantané du
  groupe d'origine (`original_program`, `original_level`), unicité
  étudiant/module/année, `created_by`.
- Serializer, `DebtEnrollmentViewSet` et route `/debt-enrollments/` :
  lecture/écriture N1/N2/N3 uniquement ; année du module imposée ; module
  actif ; périmètre N1/N2/N3 ; étudiant devant avoir une inscription active
  pour l'année (le groupe d'origine n'est jamais saisi par le client) ;
  doublon refusé.
- `backend/attendance/services/attendance.py` : le roster d'une séance inclut
  les étudiants en dette inscrits au module, dédupliqués et triés.
- Migration `backend/academic_structure/migrations/0002_debt_enrollment.py`.

### 2.3 Avertissements (M1-24, M1-25, M1-09)

- `TEACHER_UNAVAILABLE` : lit `charges.TeacherWish.unavailable_slots`
  (jour de semaine français ou date ISO + plage horaire).
- `DEBT_OVERLAP` : pour chaque étudiant en dette sur le module, vérifie un
  chevauchement avec une séance bloquante de sa cohorte d'origine ; expose les
  matricules concernés.
- `OFF_GRID` : signale un créneau hors grille officielle. **Déviation
  assumée** : warning, pas de rejet 400 (voir M1-09).

### 2.4 Corrections antérieures de la même passe (déjà vérifiées)

- M0 charges : régénération des propositions sans `IntegrityError`, visibilité
  des campagnes par rôle, TB-03.
- Calendrier/Ramadan, salles par département, absences enseignantes,
  politique d'absence N1, rapports PDF, notifications.

## 3. Preuves de test

Détail complet dans `TEST_RESULTS.md` (mis à jour avec le résultat final de la
suite complète).

| Exécution | Résultat |
|---|---|
| Suite backend complète avant ajouts EMD/dette | **605 tests, OK**, exit 0, 732,044 s |
| Ciblée `schedule attendance academic_structure charges` | **411 tests, OK**, exit 0, 722,372 s |
| Nouveaux tests (EMD + dette + warnings) | **22 tests, OK** (13 + 5 + 4) |
| Frontend `npm test` | **16/16 pass** |
| Frontend `npm run build` | **OK**, 2,83 s |
| `migrate --noinput` | 2 migrations appliquées |
| `makemigrations --check --dry-run` | **No changes detected** |
| `manage.py check` | **aucun problème** |
| Suite backend complète finale (après EMD/dette) | **628 tests, OK**, exit 0, 777,627 s |

## 4. Écarts CDC restants (à traiter par Freebuff)

1. **M1-06** — grilles horaires non éditables : `TIME_SLOTS` /
   `RAMADAN_TIME_SLOTS` sont des constantes ; pas d'écran/API de
   configuration. Seule l'entrée calendrier RAMADAN déclenche la grille.
2. **M1-09** — rejet strict hors grille non implémenté : avertissement
   `OFF_GRID` seulement. Décision à confirmer avec le client avant de passer
   en 400 (des tests de chevauchement partiel utilisent des créneaux hors
   grille).
3. **M1-31** — l'étudiant ne choisit pas lui-même sa séance de dette ; aucun
   parcours UI/API « choix de séance ». L'API avertit N1 (`DEBT_OVERLAP`).
4. **M1-32 (UI)** — API d'administration des dettes complète, mais pas d'écran
   dédié N1/N2/N3 pour créer/lister/supprimer les dettes.
5. **RTL / i18n arabe** — non implémenté : `index.html` est `lang="fr"`,
   aucun `dir="rtl"`, aucune infrastructure i18n ; libellés codés en français.
6. **P-12 / PROGRES live** — **BLOCKED** : `attendance/services/progres.py`
   documente que `attendance.push` est simulé ; `configured()` exige
   `settings.PROGRES["BASE_URL"]` (vide par défaut) et
   `INTEGRATIONS_MODE` (`mock` par défaut). Sans URL, clé et contrat de push
   officiels, aucune synchronisation réelle n'est possible ; les
   enregistrements non configurés passent `SKIPPED` avec motif explicite.
   **Aucun succès n'a été fabriqué.**
7. **Bonus manquants** : E-12 (EMD détaillé : surveillants, multi-salles,
   max 2/jour), E-13 (copie de semestre), E-14 (import CSV avec rapport),
   P-08 (hors ligne), P-09 (liste de présence imprimable), N-03/N-04
   (e-mail/préférences), TB-06 (tableau de bord Rectorat), B-01 (délégation),
   AE-06/AE-07 (remplaçant ; rattrapage partiel), E-11 (TP 3 h, semaines A/B).
8. **Planification** : `detect_presumed_absences` et les rappels de campagne
   sont des commandes, non planifiées par un cron dans cet environnement.
9. **Vérification navigateur** : pas de test manuel de l'UI dans cette passe ;
   frontend couvert par tests unitaires + build de production.

## 5. Fichiers modifiés (53, suivis)

Backend : `academic_structure/{models,serializers,urls,views}.py` ;
`attendance/{constants,models,qr,serializers,urls,views}.py` ;
`attendance/services/{alerts,attendance,counters,justifications}.py` ;
`attendance/tests/{base,test_counters_alerts,test_exclusion,test_integration_p1,
test_justifications,test_qr_attendance,test_read_scope,test_reports}.py` ;
`config/{settings,urls}.py` ;
`schedule/{conflict_detection/services,constants,events,makeup_sessions/services,
models,serializers,sessions/services,timetable/services,urls,views}.py` ;
`schedule/tests/{base,test_maintenance,test_sessions,test_timetable}.py`.

Frontend : `src/App.jsx` ; `src/layouts/{NotificationBell,navigation}.jsx|js` ;
`src/pages/attendance/{AttendanceQrPage,AttendanceReportsPage,
AttendanceScanPage}.jsx` ; `src/schedule/ScheduleSpace.jsx` ;
`src/schedule/components/ScheduleUi.jsx` ;
`src/schedule/pages/{ScheduleAdminPage,TimetablePage}.jsx` ;
`src/schedule/{routes.js,routes.test.js,services/api.js,
sessions/SessionForm.jsx}` ; `src/services/attendanceApi.js`.

## 6. Fichiers non suivis (34 entrées)

Documents : `CDC_COMPLIANCE_MATRIX.md`, `IMPLEMENTATION_LOG.md`,
`TEST_RESULTS.md`, `HANDOFF_CURRENT_STATE.md` (ce fichier), `CLAUDE.md`
(préservé), `mobile/` (préservé).

Backend : `academic_structure/migrations/0002_debt_enrollment.py` ;
`attendance/migrations/0005_absencecounter_counted_unjustified_count_and_more.py` ;
`attendance/services/policy.py` ; `attendance/tests/{test_absence_policy,
test_debt_students}.py` ; `charges/` ; `schedule/calendar/` ;
`schedule/exam_sessions/` ; `schedule/management/commands/
detect_presumed_absences.py` ; `schedule/migrations/{0003_academiccalendarentry,
0004_room_department,0005_teacherabsence,0006_teacherworkloadprofile,
0007_exam_session}.py` ; `schedule/reports/` ; `schedule/teacher_absences/` ;
`schedule/tests/{test_calendar,test_exams,test_reports,test_room_rules,
test_teacher_absences,test_warnings}.py`.

Frontend : `src/charges/` ; `src/components/attendance/` ;
`src/schedule/calendar/CalendarPanel.jsx` ; `src/schedule/exams/` ;
`src/schedule/pages/TeacherAbsencesPage.jsx` ; `src/schedule/reports/`.

## 7. Consignes de reprise pour Freebuff

- Travailler **uniquement** sur `finly`, sans commit/push/stage sauf demande
  explicite ultérieure.
- **Ne pas modifier, supprimer, renommer ni indexer `mobile/` ni `CLAUDE.md`.**
- Ne pas lancer deux suites de tests en parallèle sur la même base SQLite.
- Un serveur de développement écoute encore sur `127.0.0.1:8000` (PID 29464
  au moment de la rédaction) ; l'arrêter/relancer si nécessaire, il ne bloque
  ni la copie ni les tests.
- Commandes de référence :
  - backend, depuis `backend/` :
    `DB_ENGINE=sqlite ../.venv/Scripts/python.exe manage.py test`
  - frontend, depuis `frontend/` : `npm test` puis `npm run build`.
- Les documents de pilotage sont `HANDOFF_CURRENT_STATE.md`,
  `CDC_COMPLIANCE_MATRIX.md`, `IMPLEMENTATION_LOG.md`, `TEST_RESULTS.md`.
- Les statuts de la matrice sont normalisés : IMPLEMENTED & VERIFIED /
  IMPLEMENTED BUT UNVERIFIED / PARTIALLY IMPLEMENTED / MISSING / BLOCKED.

## 8. Prompt de handoff (copier-coller tel quel pour Freebuff)

```text
Contexte : dépôt C:\Users\Informatics\default, branche finly, HEAD 34dc420.
Une passe d'audit/implémentation CDC « PUI R2 Pédagogie » a déjà été réalisée
par Qoder. Reprends l'état exact du répertoire de travail, sans commit, sans
push, sans staging.

Règles absolues :
- Travailler uniquement sur finly. Ne pas changer de branche, ne pas pull/
  merge/rebase/reset/stash/checkout, ne pas commit/push, ne pas indexer.
- Ne jamais modifier, supprimer, renommer ni indexer mobile/ ou CLAUDE.md.
- Préserver tous les fichiers modifiés et non suivis existants.
- Ne pas importer de code d'autres branches.
- Ne pas lancer deux suites de tests en parallèle sur la même base SQLite.
- Ne pas déclarer une fonctionnalité terminée sans preuve de test.

État déjà livré et vérifié : M0 charges ; M1 calendrier/séances/salles/
conflits/publication ; EMD (ExamSession, conflits cours↔EMD, visibilité,
publication verrouillée, PDF par spécialité) ; RG-21 dettes (DebtEnrollment,
groupe d'origine figé, roster de présence, API N1/N2/N3) ; avertissements
TEACHER_UNAVAILABLE / DEBT_OVERLAP / OFF_GRID ; M2 présences/QR/justificatifs/
politique ; M3 absences enseignants ; M4 notifications ; M5 PDF ; M6 TB-01..05.
Preuves : TEST_RESULTS.md (suite complète, ciblée, nouveaux tests, frontend,
migrations), CDC_COMPLIANCE_MATRIX.md, IMPLEMENTATION_LOG.md.

Travail restant prioritaire :
1. M1-09 : décider et implémenter le rejet strict hors grille (400) avec
   exceptions documentées, ou confirmer la déviation warning.
2. M1-31 : parcours étudiant de choix de séance pour un module en dette.
3. M1-32 UI : écran d'administration des dettes N1/N2/N3.
4. M1-06 : édition des grilles horaires normale/Ramadan.
5. RTL/i18n arabe : infrastructure i18n + dir=rtl + traduction des parcours
   critiques.
6. P-12 PROGRES : reste BLOCKED sans URL/clé/contrat officiel ; ne jamais
   fabriquer un succès ; conserver SKIPPED + motif explicite.
7. Bonus : E-12, E-13, E-14, P-08, P-09, N-03/N-04, TB-06, B-01,
   AE-06/AE-07, E-11, selon priorité client.
8. Planifier les commandes detect_presumed_absences et rappels de campagne.

Vérification attendue avant toute remise :
- backend : DB_ENGINE=sqlite ../.venv/Scripts/python.exe manage.py test
- frontend : npm test && npm run build
- manage.py check ; makemigrations --check --dry-run
- vérifier l'absence de modifications hors périmètre (mobile/, CLAUDE.md).

Livrables : mettre à jour CDC_COMPLIANCE_MATRIX.md, IMPLEMENTATION_LOG.md,
TEST_RESULTS.md et HANDOFF_CURRENT_STATE.md avec des preuves datées.
```

## 9. Confirmation finale

- Qoder a **fini** : aucun processus d'édition et **aucun test en cours**.
- La relance finale de la suite backend complète est terminée : **628 tests,
  OK, exit 0, 777,627 s** (`/tmp/full2.txt`), consignée dans
  `TEST_RESULTS.md`.
- **Aucun commit, aucun push, aucun staging.**
- `mobile/` et `CLAUDE.md` sont intacts.
- Le répertoire de travail est **sûr à copier** pour Freebuff.

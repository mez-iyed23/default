# CDC_COMPLIANCE_MATRIX — PUI R2 Pédagogie (`finly`)

Statuts autorisés : **IMPLEMENTED & VERIFIED**, **IMPLEMENTED BUT UNVERIFIED**,
**PARTIALLY IMPLEMENTED**, **MISSING**, **BLOCKED**.

Preuves : chemins backend/frontend et suites de tests. La suite backend
complète et les résultats détaillés figurent dans `TEST_RESULTS.md`.

## M0 — Fiches de vœux & affectation des charges

| ID | Exigence | Backend | Frontend | Tests / preuve | Statut | Écart / dépendance |
|---|---|---|---|---|---|---|
| M0-01 | N1 ouvre/ferme une campagne | `charges/services.py`, `views.py` | `charges/ChargesPage.jsx` | `charges/tests/test_campaigns.py` | IMPLEMENTED & VERIFIED | — |
| M0-02 | ≥ 3 choix classés au dépôt | `charges/services.py` (`save_wishes`) | `ChargesPage` (rangs) | `test_campaigns.py` | IMPLEMENTED & VERIFIED | — |
| M0-03 | Créneaux préférés / indisponibles | `TeacherWish.preferred_slots/unavailable_slots` | `WishSheet` | `test_campaigns.py` | IMPLEMENTED & VERIFIED | — |
| M0-04 | Édition jusqu'à la fermeture | `save_wishes` (statut OPEN) | `WishSheet` désactivé sinon | `test_campaigns.py` | IMPLEMENTED & VERIFIED | — |
| M0-05 | Statut et échéances affichés | API campagne | `ChargesPage` | build frontend | IMPLEMENTED & VERIFIED | — |
| M0-06 | Rappel automatique J-2 | `send_reminders` | notification M4 | `test_campaigns.py`, `notifications/tests.py` | IMPLEMENTED & VERIFIED | Commande/cron à planifier en prod (hors code) |
| M0-07 | Propositions (préférences, équilibrage) | `generate_proposals` | `ProposalBoard` | `test_proposals.py` | IMPLEMENTED & VERIFIED | — |
| M0-08 | Ajustement manuel N1 | endpoints adjust/confirm | `ProposalBoard` | `test_proposals.py` | IMPLEMENTED & VERIFIED | — |
| M0-09 | Vacataires sans vœux, affectation directe | `confirm_direct` | formulaire vacataire | `test_proposals.py` | IMPLEMENTED & VERIFIED | — |
| M0-10 | Formule (CM+TD×w+TP×w)×1,5 | `WORKLOAD_*`, services | TB-03 | `test_proposals.py` | IMPLEMENTED & VERIFIED | — |
| M0-11 | Référence par grade, sous/surcharge | `TeacherWorkloadProfile` | TB-03 | `test_proposals.py` | IMPLEMENTED & VERIFIED | — |
| M0-12 | Validation avant confirmation | services | `ProposalBoard` | `test_proposals.py` | IMPLEMENTED & VERIFIED | — |
| M0-13 | Notification des enseignants affectés | `notify`/`notify_many` | cloche M4 | `test_proposals.py` | IMPLEMENTED & VERIFIED | — |
| M0-14 | Affectations confirmées alimentent M1 | `TeachingAssignment.get_or_create` | — | `test_proposals.py` | IMPLEMENTED & VERIFIED | M1 lit `TeachingAssignment` |
| M0-15 | Explication parcours vœux → M1 | docs/UI | textes `ChargesPage` | revue code | IMPLEMENTED & VERIFIED | — |

## M1 — Calendrier, salles, emploi du temps, conflits, EMD

| ID | Exigence | Backend | Frontend | Tests / preuve | Statut | Écart / dépendance |
|---|---|---|---|---|---|---|
| M1-01 | Calendrier universitaire géré par l'autorité | `schedule/calendar/` | `CalendarPanel.jsx` | `test_calendar.py` | IMPLEMENTED & VERIFIED | — |
| M1-02 | Jours fériés, vacances, Ramadan, périodes | `AcademicCalendarEntry` | `CalendarPanel` | `test_calendar.py` | IMPLEMENTED & VERIFIED | — |
| M1-03 | Séances datées depuis un modèle hebdomadaire | `create_sessions` (`repeat_until`) | `SessionForm` | `test_sessions.py` | IMPLEMENTED & VERIFIED | — |
| M1-04 | Pas de séance férié/vacances | `calendar.services.is_blocked` | — | `test_calendar.py`, `test_sessions.py` | IMPLEMENTED & VERIFIED | — |
| M1-05 | Grille Ramadan appliquée | `slot_grid`, `RAMADAN_TIME_SLOTS` | `Slots` via API | `test_calendar.py` | IMPLEMENTED & VERIFIED | — |
| M1-06 | N1 configure grilles normale/Ramadan | grilles codées en constantes ; Ramadan via entrée calendrier | lecture seule | `test_calendar.py` | PARTIALLY IMPLEMENTED | Pas d'écran/API d'édition des grilles (constantes `TIME_SLOTS`/`RAMADAN_TIME_SLOTS`) ; configuration = entrée calendrier RAMADAN |
| M1-07 | Semaine dimanche–jeudi | `WORKING_WEEKDAYS` | — | `test_sessions.py` | IMPLEMENTED & VERIFIED | — |
| M1-08 | Créneaux officiels + pause 12:50–13:00 | `TIME_SLOTS`, `LUNCH_BREAK` | `SessionForm` | `test_sessions.py` | IMPLEMENTED & VERIFIED | Voir M1-09 pour la stricte appartenance |
| M1-09 | Rejet strict hors grille | avertissement `OFF_GRID` seulement | warnings affichés | `test_warnings.py` | PARTIALLY IMPLEMENTED | **Déviation** : les créneaux hors grille sont acceptés (warning, pas 400) ; exceptions assumées pour rattrapages/ajustements et tests de chevauchement partiel |
| M1-10 | Séances réelles (affectations, groupes, salles) | `SessionCreate/Update` | `ScheduleAdminPage` | `test_sessions.py` | IMPLEMENTED & VERIFIED | — |
| M1-11 | EDT personnalisé enseignant/étudiant | `visible_sessions`, semaine/semestre/ICS | `TimetablePage` | `test_timetable.py` | IMPLEMENTED & VERIFIED | — |
| M1-12 | N2 alloue les salles aux départements | `Room.department`, `update_room` | `RoomsPage` | `test_room_rules.py` | IMPLEMENTED & VERIFIED | — |
| M1-13 | N1 limité aux salles allouées | `room_availability` | `SessionForm` | `test_room_rules.py` | IMPLEMENTED & VERIFIED | — |
| M1-14 | Pas de double réservation de salle | `find_conflicts` | warnings/conflits | `test_conflicts.py` | IMPLEMENTED & VERIFIED | — |
| M1-15 | Capacité et type de salle bloquants | `validate_room`, `ALLOWED_ROOM_KINDS` | `SessionForm` | `test_room_rules.py` | IMPLEMENTED & VERIFIED | — |
| M1-16 | R13 maintenance simulée | `integrations/r13`, `maintenance` | `RoomsPage` | `test_maintenance.py` | IMPLEMENTED & VERIFIED | Simulation explicitement documentée |
| M1-17 | Occupation / disponibilité affichées | `room_occupancy`, availability | `RoomsPage`, `ReportsPage` | `test_reports.py` | IMPLEMENTED & VERIFIED | — |
| M1-18 | Conflits enseignants inter-départements | `find_conflicts` (teacher_id global) | — | `test_conflicts.py` | IMPLEMENTED & VERIFIED | — |
| M1-19 | Conflits salle/groupe | `find_conflicts` | — | `test_conflicts.py` | IMPLEMENTED & VERIFIED | — |
| M1-20 | CM bloque toute la section | `find_conflicts` (group_label vide) | — | `test_conflicts.py` | IMPLEMENTED & VERIFIED | — |
| M1-21 | Conflits EMD | `ExamSession`, `find_conflicts`, `exam_conflicts` | `ExamsPage` | `test_exams.py` | IMPLEMENTED & VERIFIED | — |
| M1-22 | Avertissement > 4 séances/jour enseignant | `find_warnings` | `SessionForm` | `test_room_rules.py` | IMPLEMENTED & VERIFIED | — |
| M1-23 | Avertissement > 5 séances/jour groupe | `find_warnings` | `SessionForm` | `test_room_rules.py` | IMPLEMENTED & VERIFIED | — |
| M1-24 | Avertissement indisponibilité enseignant | `find_warnings` + `TeacherWish` | warnings | `test_warnings.py` | IMPLEMENTED & VERIFIED | — |
| M1-25 | Avertissement chevauchement étudiant débiteur | `_debt_overlap` | warnings | `test_warnings.py` | IMPLEMENTED & VERIFIED | — |
| M1-26 | ≥ 3 suggestions valides justifiées | `suggest_resolutions` | `SessionForm` | `test_conflicts.py` | IMPLEMENTED & VERIFIED | — |
| M1-27 | Rapports de conflits | `conflict_report` | `ScheduleAdminPage` | `test_conflicts.py` | IMPLEMENTED & VERIFIED | Périmètre = séances (pas EMD) |
| M1-28 | Étudiants gardés dans leur groupe d'origine | `DebtEnrollment.original_*` | — | `test_debt_students.py` | IMPLEMENTED & VERIFIED | — |
| M1-29 | Inscription individuelle à un module en dette | `DebtEnrollment` + API | API uniquement | `test_debt_students.py` | IMPLEMENTED & VERIFIED | UI d'administration dette : voir M1-32 |
| M1-30 | Détection des chevauchements de dette | `_debt_overlap` | warnings | `test_warnings.py` | IMPLEMENTED & VERIFIED | — |
| M1-31 | L'étudiant choisit la séance appropriée | — | — | — | MISSING | Aucun parcours « choix de séance » pour l'étudiant ; l'API avertit seulement N1 |
| M1-32 | Suivi des présences dans le groupe en dette | `enrolled_roster(module=...)` | feuilles M2 | `test_debt_students.py` | IMPLEMENTED & VERIFIED | Pas d'écran dédié d'administration des dettes (API N1/N2/N3) |
| M1-33 | Validation de l'EDT avant publication | `publication/services.py` | `ScheduleAdminPage` | `test_publication.py` | IMPLEMENTED & VERIFIED | — |
| M1-34 | Publication + piste d'audit | audit + publications | `ScheduleAdminPage` | `test_publication.py` | IMPLEMENTED & VERIFIED | — |
| M1-35 | Séances datées correctes | `create_sessions` | — | `test_sessions.py` | IMPLEMENTED & VERIFIED | — |
| M1-36 | EMD mêmes règles de conflit | `exam_sessions/services.py` | `ExamsPage` | `test_exams.py` | IMPLEMENTED & VERIFIED | — |
| M1-37 | EMD visibles aux utilisateurs concernés | `visible_exams` | `ExamsPage` | `test_exams.py` | IMPLEMENTED & VERIFIED | — |

## M2 — Présences étudiantes

| ID | Exigence | Backend | Frontend | Tests / preuve | Statut |
|---|---|---|---|---|---|
| M2-01 | Ouverture sur séance planifiée | `open_session` | `AttendancePage` | `test_manual_attendance.py` | IMPLEMENTED & VERIFIED |
| M2-02 | Marquage manuel présent/absent | `mark_record` | `TeacherAttendancePage` | `test_manual_attendance.py` | IMPLEMENTED & VERIFIED |
| M2-03 | Seuls les inscrits du groupe | roster P1 + dette | — | `test_manual_attendance.py`, `test_debt_students.py` | IMPLEMENTED & VERIFIED |
| M2-04 | Clôture par l'enseignant | `close_session` | `AttendancePage` | `test_manual_attendance.py` | IMPLEMENTED & VERIFIED |
| M2-05 | QR lié à la vraie séance | `qr.py` | `AttendanceQrPage` | `test_qr_attendance.py` | IMPLEMENTED & VERIFIED |
| M2-06 | Rafraîchissement toutes les 20 s | `QR_TTL` | polling QR | `test_qr_attendance.py` | IMPLEMENTED & VERIFIED |
| M2-07 | Expiration/association validées serveur | `scan_qr` | — | `test_qr_attendance.py` | IMPLEMENTED & VERIFIED |
| M2-08 | Seuls les inscrits peuvent scanner | `scan_qr` | — | `test_qr_attendance.py` | IMPLEMENTED & VERIFIED |
| M2-09 | Rejets expiré/invalide/doublon/fermé/hors groupe | codes d'erreur | messages UI | `test_qr_attendance.py` | IMPLEMENTED & VERIFIED |
| M2-10 | Un enregistrement par étudiant/séance | contrainte DB | — | `test_qr_attendance.py` | IMPLEMENTED & VERIFIED |
| M2-11 | Scan caméra in-app uniquement | — | `AttendanceScanPage` | revue frontend | IMPLEMENTED & VERIFIED |
| M2-12 | Absents = non-scannés à la clôture | `close_session` | — | `test_qr_attendance.py` | IMPLEMENTED & VERIFIED |
| M2-13 | Compteurs par étudiant/module | `AbsenceCounter` | TB-01 | `test_counters_alerts.py` | IMPLEMENTED & VERIFIED |
| M2-14 | N1 configure les modules comptés | `absence-policy` | `AbsencePolicyCard` | `test_absence_policy.py` | IMPLEMENTED & VERIFIED |
| M2-15 | CM exclu par défaut | politique défaut | — | `test_absence_policy.py` | IMPLEMENTED & VERIFIED |
| M2-16 | Seules absences injustifiées comptées | compteurs | — | `test_counters_alerts.py` | IMPLEMENTED & VERIFIED |
| M2-17 | Seuil 5 par défaut | constante | — | `test_counters_alerts.py` | IMPLEMENTED & VERIFIED |
| M2-18 | Pré-alerte à 5, alerte au-delà | `threshold_reached` | TB-01 | `test_counters_alerts.py` | IMPLEMENTED & VERIFIED |
| M2-19 | Justificatif sous 3 jours ouvrés | `justifications.py` | `JustificationsPage` | `test_justifications.py` | IMPLEMENTED & VERIFIED |
| M2-20 | Upload PDF | `document` | formulaire | `test_justifications.py` | IMPLEMENTED & VERIFIED |
| M2-21 | Accès documents restreint | `visible/decide` | téléchargement protégé | `test_justifications.py` | IMPLEMENTED & VERIFIED |
| M2-22 | Décision N1 avec motif | `decide` | revue | `test_justifications.py` | IMPLEMENTED & VERIFIED |
| M2-23 | Justification acceptée recalcule | `recalculate` | — | `test_justifications.py` | IMPLEMENTED & VERIFIED |
| M2-24 | Enseignant notifié, sans décision | `notify` | cloche | `test_justifications.py` | IMPLEMENTED & VERIFIED |

## M3 — Absences enseignants

| ID | Exigence | Backend | Frontend | Tests | Statut |
|---|---|---|---|---|---|
| M3-01 | Déclaration avant séance | `teacher_absences` | `TeacherAbsencesPage` | `test_teacher_absences.py` | IMPLEMENTED & VERIFIED |
| M3-02 | Absence présumée à +15 min | commande `detect_presumed_absences` | — | `test_teacher_absences.py` | IMPLEMENTED & VERIFIED (commande à planifier) |
| M3-03 | N1 notifié immédiatement | `notify` | cloche | `test_teacher_absences.py` | IMPLEMENTED & VERIFIED |
| M3-04 | Régularisation enseignant | endpoint regularize | page | `test_teacher_absences.py` | IMPLEMENTED & VERIFIED |
| M3-05 | N1 confirme/efface | décision | page | `test_teacher_absences.py` | IMPLEMENTED & VERIFIED |
| M3-06 | Étudiants voient séances annulées | statut CANCELLED | EDT | `test_teacher_absences.py` | IMPLEMENTED & VERIFIED |
| M3-07 | Tableau de bord N1 | `teacher_absences` | TB-02 | `test_teacher_absences.py` | IMPLEMENTED & VERIFIED |

## M4 — Notifications

| ID | Exigence | Preuve | Statut |
|---|---|---|---|
| M4-01 | Centre in-app A1/A2/N1 | `notifications/tests.py`, `NotificationBell.jsx` | IMPLEMENTED & VERIFIED |
| M4-02 | Compteur non lus | unread-count + polling | IMPLEMENTED & VERIFIED |
| M4-03 | Historique | liste + read/read-all | IMPLEMENTED & VERIFIED |
| M4-04 | Lien vers l'objet/page | `target_type` + liens profonds | IMPLEMENTED & VERIFIED |
| M4-05 | Matrice d'événements CDC | 16 émissions (M0/M1/M2/M3) | IMPLEMENTED & VERIFIED (couverture des événements implémentés) |
| M4-06 | Mise à jour sans rechargement | polling 30 s/20 s | IMPLEMENTED & VERIFIED |
| M4-07 | Visibilité par rôle/propriété | `notifications/services.py` | IMPLEMENTED & VERIFIED |
| M4-08 | Pas de notifications décoratives | émissions dans services métier | IMPLEMENTED & VERIFIED |

## M5 — Éditions PDF et rapports

| ID | Exigence | Backend | Tests | Statut |
|---|---|---|---|---|
| M5-01 | EDT PDF par spécialité | `reports/timetable_pdf` | `test_reports.py` | IMPLEMENTED & VERIFIED |
| M5-02 | EMD PDF par spécialité | `reports/exam_pdf`, `reports/emd.pdf` | `test_exams.py` | IMPLEMENTED & VERIFIED |
| M5-03 | EDT PDF par enseignant | `timetable_pdf(teacher_id)` | `test_reports.py` | IMPLEMENTED & VERIFIED |
| M5-04 | Plan d'occupation avec % | `occupancy_pdf` | `test_reports.py` | IMPLEMENTED & VERIFIED |
| M5-05 | Charge hebdomadaire détaillée | `workload_pdf` (CM/TD/TP, poids, référence, écart) | `test_reports.py` | IMPLEMENTED & VERIFIED |
| M5-06 | PDF depuis la base + permissions | services + `_scope` | `test_reports.py` | IMPLEMENTED & VERIFIED |

## M6 — Tableaux de bord

| ID | Exigence | Preuve | Statut |
|---|---|---|---|
| TB-01 | Absences par module/groupe + dépassements | `AttendanceReportsPage`, `listerCompteurs` | IMPLEMENTED & VERIFIED |
| TB-02 | Absences enseignants + séances à traiter | `TeacherAbsencesPage` | IMPLEMENTED & VERIFIED |
| TB-03 | Vœux, couverture, sous/surcharge | `ChargesPage` Dashboard | IMPLEMENTED & VERIFIED |
| TB-04 | Occupation des salles du département | `ReportsPage` | IMPLEMENTED & VERIFIED |
| TB-05 | Comparaison des départements de la faculté | `ReportsPage` | IMPLEMENTED & VERIFIED |
| TB-06 (bonus) | Rectorat, 8 facultés | — | MISSING |
| M6-P | Périmètre N1/N2, pas de fuite A1/A2 | tests RBAC | IMPLEMENTED & VERIFIED |

## Règles métier

| Règle | Statut | Écart |
|---|---|---|
| RG-01 semaine dim–jeu | IMPLEMENTED & VERIFIED | — |
| RG-02 grilles normale/Ramadan | IMPLEMENTED & VERIFIED | Configuration des grilles : voir M1-06 |
| RG-03 hiérarchie | IMPLEMENTED & VERIFIED | — |
| RG-04 conflits enseignants inter-départements | IMPLEMENTED & VERIFIED | — |
| RG-05 salles N2/N1, chevauchement, maintenance | IMPLEMENTED & VERIFIED | — |
| RG-06 CM/EMD bloquent la section | IMPLEMENTED & VERIFIED | — |
| RG-07 capacité/type bloquants | IMPLEMENTED & VERIFIED | — |
| RG-08 charges, indispo, dettes = avertissements | IMPLEMENTED & VERIFIED | — |
| RG-09 ouverture/scan +15 min/clôture | PARTIALLY IMPLEMENTED | Ouverture et scan bornés à [début planifié, début + 15 min] bornes incluses : `attendance/services/attendance.py` (`scheduled_start`, `ensure_attendance_window`, `ATTENDANCE_WINDOW_MINUTES = 15`), preuves `attendance/tests/test_time_window.py` (19 tests) et `schedule/tests/test_integration.py` (horaire M1 prioritaire sur un créneau libre, scan borné à +15 min) ; horaire pris dans la séance M1 liée (`timetable_session_id`) sinon dans un créneau horaire explicite (`08:00-09:30`) ; l'appartenance au groupe (403) et la validité du jeton (400) sont vérifiées avant la fenêtre |
| RG-09 (suite) | PARTIALLY IMPLEMENTED | Reste à faire : la clôture n'est pas bornée à la fin planifiée (libellé CDC de la clause « clôture » non présent dans le dépôt, comportement existant préservé) ; une feuille ouverte avec un créneau libre sans horaire (ex. `TD 10:15`) n'a pas d'horaire planifié et n'est donc pas bornée ; le pointage manuel (`mark` / `bulk_mark`) et la clôture ne sont pas bornés (RG-09 vise l'ouverture et le scan) |
| RG-10 QR 20 s, unicité, rejets | IMPLEMENTED & VERIFIED | — |
| RG-11 comptage par module, CM exclu | IMPLEMENTED & VERIFIED | — |
| RG-12 seuil 5 / alerte 6e | IMPLEMENTED & VERIFIED | — |
| RG-13 3 jours ouvrés + recalcul | IMPLEMENTED & VERIFIED | — |
| RG-14 absence présumée +15 min | IMPLEMENTED & VERIFIED | Commande à planifier |
| RG-15 formule de charge | IMPLEMENTED & VERIFIED | — |
| RG-16 piste d'audit | IMPLEMENTED & VERIFIED | — |
| RG-17 3 choix + édition + rappel J-2 | IMPLEMENTED & VERIFIED | Rappel via commande/cron |
| RG-18 référence par grade, sous/surcharge | IMPLEMENTED & VERIFIED | — |
| RG-19 calendrier Rectorat | IMPLEMENTED & VERIFIED | Entrées de calendrier par portée |
| RG-20 génération datée hors vacances + Ramadan | IMPLEMENTED & VERIFIED | — |
| RG-21 dettes : groupe d'origine, inscription, présence | IMPLEMENTED & VERIFIED | Choix de séance par l'étudiant : MISSING (M1-31) ; UI d'admin dette absente |
| RG-22 vacataires sans vœux | IMPLEMENTED & VERIFIED | — |

## Bonus

| ID | Exigence | Statut | Écart |
|---|---|---|---|
| AE-06/AE-07 | Enseignant remplaçant + rattrapage | PARTIALLY IMPLEMENTED | Rattrapage complet (demande/décision) ; remplaçant non géré |
| E-11 | TP 3 h, semaines A/B, sous-groupes TP | PARTIALLY IMPLEMENTED | Sous-groupes (`group_label`) ; TP 3 h et semaines A/B absents |
| E-12 | EMD détaillé (surveillants, multi-salles, listes, max 2/jour) | MISSING | Modèle EMD simple uniquement |
| E-13 | Copie d'un semestre précédent | MISSING | — |
| E-14 | Import CSV avec rapport de conflits | MISSING | — |
| E-15 | Export iCal | IMPLEMENTED & VERIFIED | — |
| P-08 | Présences hors ligne | MISSING | Hors périmètre web actuel |
| P-09 | Liste de présence imprimable | MISSING | PDF de rapports P-10 disponible |
| P-10 | Rapport présences PDF/CSV | IMPLEMENTED & VERIFIED | — |
| P-11/W4 | Exclusion (N1 propose, N2 décide, PDF QR, PROGRES) | IMPLEMENTED & VERIFIED | Push PROGRES : voir P-12 |
| P-12 | Synchronisation PROGRES | BLOCKED | Voir ci-dessous |
| N-03 | Notifications e-mail | MISSING | — |
| N-04 | Préférences de canal | MISSING | — |
| TB-06 | Tableau de bord Rectorat | MISSING | — |
| B-01 | Délégation des droits du chef | MISSING | — |
| B-02 | Ressources pédagogiques (upload, par module, accès, versions) | IMPLEMENTED & VERIFIED | `uploads/`, `versioning/`, `/resources` |

## Éléments bloqués — preuve

- **P-12 / PROGRES live** : `attendance/services/progres.py` documente que le
  socle P1 n'expose que `students.list/get/health` et que l'opération
  `attendance.push` est **simulée** ; `configured()` exige
  `settings.PROGRES["BASE_URL"]` (vide par défaut) et `INTEGRATIONS_MODE`
  (`mock` par défaut). Sans URL, clé et contrat de push officiels, toute
  synchronisation réelle est impossible ; en mode non configuré les
  enregistrements passent `SKIPPED` avec le motif explicite. Aucun succès
  n'est simulé.
- **R13** : intégration explicitement simulée par le CDC (`INTEGRATIONS_MODE=mock`).

## Synthèse

- MVP M0–M6 : implémenté et vérifié, sauf M1-06 (grilles non éditables),
  M1-09 (hors grille non bloquant), M1-31 (choix de séance étudiant) et
  l'UI d'administration des dettes (API complète, M1-32).
- Bonus : iCal, P-10, P-11 et B-02 vérifiés ; le reste partiel, manquant ou
  bloqué (PROGRES).

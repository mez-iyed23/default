# TEST_RESULTS — PUI R2 Pédagogie (`finly`)

Toutes les exécutions backend utilisent SQLite (`DB_ENGINE=sqlite`) et le venv
`../.venv/Scripts/python.exe`, depuis `backend/`. Aucun test n'a été lancé en
double sur la même base.

## 1. Suite backend complète — référence (avant EMD/dette)

| Commande | Résultat | Durée | Sortie |
|---|---|---|---|
| `manage.py test` | **605 tests, OK**, exit 0 | 732,044 s | `/tmp/full1.txt` |
| `manage.py test` (relance finale, après EMD/dette) | **628 tests, OK**, exit 0 | 777,627 s | `/tmp/full2.txt` |

La première exécution précédait l'ajout d'`ExamSession` et de
`DebtEnrollment` ; elle sert de référence pour les régressions. La relance
finale inclut les 22 nouveaux tests EMD/dette/avertissements et l'ensemble
des tests antérieurs : **aucune régression**.

## 2. Suites ciblées M0 + M1 + M2 + structure

| Commande | Résultat | Sortie |
|---|---|---|
| `manage.py test schedule attendance academic_structure charges` | **411 tests, OK**, exit 0 (722,372 s) | `/tmp/target1.txt` |

## 3. Nouveaux tests EMD / RG-21 / avertissements

| Commande | Résultat | Sortie |
|---|---|---|
| `manage.py test attendance.tests.test_debt_students schedule.tests.test_warnings schedule.tests.test_exams` | **22 tests, OK** | console |

Détail :
- `schedule.tests.test_exams` : 13 tests.
- `attendance.tests.test_debt_students` : 5 tests.
- `schedule.tests.test_warnings` : 4 tests.

## 4. Frontend

| Commande | Résultat |
|---|---|
| `npm test` (`node --test "src/**/*.test.js"`) | **16/16 pass**, 0 fail |
| `npm run build` | **OK**, `✓ built in 2.83s` (avertissement chunk > 500 kB, non bloquant) |

## 5. Base de données et intégrité du schéma

| Commande | Résultat |
|---|---|
| `manage.py migrate --noinput` | `academic_structure.0002_debt_enrollment` OK ; `schedule.0007_exam_session` OK |
| `manage.py makemigrations --check --dry-run` | **No changes detected** |
| `manage.py check` | **System check identified no issues** |

## 6. Couverture fonctionnelle vérifiée (par les tests)

- M0 charges : campagnes, vœux classés, propositions/régénération, tableau
  TB-03, vacataires, visibilité par périmètre.
- M1 : calendrier/Ramadan, séances et séries, salle/capacité/type,
  maintenance R13 simulée, conflits enseignant/salle/groupe/CM, suggestions,
  publication/audit, EMD (conflits cours↔EMD, visibilité, PDF).
- M2 : appel manuel, QR 20 s et anti-fraude, compteurs/seuils/politique N1,
  justificatifs (3 jours ouvrés, décision, recalcul), dette (roster, API,
  chevauchement).
- M3 : déclaration/régularisation/confirmation, absence présumée.
- M4 : centre de notifications, compteur, liens, visibilité.
- M5 : PDF EDT (spécialité/enseignant), EMD, occupation, charge.
- M6 : TB-01 à TB-05 avec périmètre N1/N2/N3.
- RBAC : refus A3 sur M1, hors-périmètre 403/404, étudiants limités à leurs
  données, justificatifs protégés.

## 7. Limites connues de la vérification

- Pas de test navigateur manuel dans cette passe ; le frontend est vérifié
  par les tests unitaires et le build de production.
- PROGRES live non testé (non configurable, contrat de push simulé) : voir
  matrice (BLOCKED).
- Les commandes planifiées (`detect_presumed_absences`, rappels de campagne)
  ne sont pas exécutées par un cron dans cet environnement.

# Schéma de base de données — R2 Pédagogie

Base de données relationnelle (PostgreSQL en référence, SQLite en repli local).
Le schéma est piloté par les migrations Django (`backend/*/migrations/`).

## ERD (Mermaid)

```mermaid
erDiagram
    User ||--o{ UserRole : "a"
    Role ||--o{ UserRole : "attribue"
    Faculty ||--o{ Department : "contient"
    Department ||--o{ Program : "propose"
    AcademicYear ||--o{ Semester : "cadre"
    Program ||--o{ Semester : "structure"
    Program ||--o{ TeachingUnit : "decoupe"
    Semester ||--o{ TeachingUnit : "semestre"
    TeachingUnit ||--o{ Module : "regroupe"
    Module ||--o{ ModuleGroup : "groupes"
    ModuleGroup ||--o{ Enrollment : "inscrit"
    User ||--o{ Enrollment : "etudiant"
    User ||--o{ TeachingAssignment : "enseignant"
    Module ||--o{ TeachingAssignment : "module"

    SemesterEDT ||--o{ Seance : "emploie"
    Module ||--o{ Seance : "module"
    ModuleGroup ||--o{ Seance : "groupe"
    User ||--o{ Seance : "enseignant"
    Salle ||--o{ Seance : "salle"
    Creneau ||--o{ Seance : "creneau"
    SemestreEDT ||--|| EmploiDuTemps : "etat"

    Module ||--o{ AttendanceSession : "module"
    AttendanceSession ||--o{ AttendanceRecord : "feuille"
    User ||--o{ AttendanceRecord : "etudiant"
    AttendanceRecord ||--o{ Justification : "justificatif"
    Module ||--o{ AbsenceCounter : "module"
    User ||--o{ AbsenceCounter : "etudiant"

    Module ||--o{ Resource : "module"
    Resource ||--o{ ResourceVersion : "versions"
    User ||--o{ Resource : "depose"
    ResourceCategory ||--o{ Resource : "categorie"
```

## Tables principales

| Domaine | Tables |
| --- | --- |
| Authentification / autorisation | `authentication_user`, `authorization_role`, `authorization_userrole` |
| Structure académique | `academic_structure_faculty`, `academic_structure_department`, `academic_structure_program`, `academic_structure_academicyear`, `academic_structure_semester`, `academic_structure_teachingunit`, `academic_structure_module`, `academic_structure_modulegroup`, `access_control_enrollment`, `access_control_teachingassignment` |
| Emploi du temps (M1) | `timetable_semestre`, `timetable_emploi_du_temps`, `timetable_creneau`, `timetable_salle`, `timetable_seance`, `timetable_demandemodification`, `timetable_notification`, `timetable_journalaction` |
| Présences (M2) | `attendance_attendancesession`, `attendance_attendancerecord`, `attendance_justification`, `attendance_absencecounter` |
| Ressources (M3) | `uploads_resource`, `uploads_resourceversion`, `organization_resourcecategory` |
| Notifications | `notifications_notification` |

## Notes

- Toutes les clés étrangères vers l'utilisateur référencent `AUTH_USER_MODEL` (`authentication.User`).
- Les suppressions sont protégées (`PROTECT`) sur les entités académiques et d'emploi du temps pour préserver l'historique.
- Les compteurs d'absence (`AbsenceCounter`) stockent le taux d'absentéisme (`absence_rate`) et le seuil d'alerte (`threshold_value`, `threshold_reached`).

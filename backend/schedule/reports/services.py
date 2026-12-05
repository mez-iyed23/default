"""CDC M5 (editions PDF) et M6 (TB-04, TB-05) : rapports reels, issus de la base.

Aucune donnee inventee : chaque ligne est calculee a partir des seances, des
salles et des inscriptions P1. Le generateur PDF reutilise celui du socle
(``attendance.services.pdf``, sans dependance externe) ; il est importe
paresseusement pour ne pas coupler M1 a P3 au chargement des applications.

Perimetre : N1 ne voit que son departement, N2 toute sa faculte, N3 tout
(``permissions.admin_program_ids``). Les PDF respectent le meme perimetre.
"""
from __future__ import annotations

from datetime import date, datetime, time, timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db.models import Q
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from academic_structure.models import Department, Program, Semester, StudentEnrollment
from core.exceptions import PermissionDeniedError

from ..constants import (
    ADMIN_ROLES,
    BLOCKING_STATUSES,
    OPEN_ABSENCE_STATUSES,
    ROOM_WEEKLY_OFFER_HOURS,
    WORKING_WEEKDAYS,
    WORKLOAD_HOUR_FACTOR,
    WORKLOAD_WEIGHTS,
    PublicationStatus,
    SessionStatus,
)
from ..calendar.services import slot_grid
from ..department_settings.services import effective_grade_reference, effective_weights
from ..models import (
    ExamSession,
    Room,
    ScheduleSession,
    TeacherAbsence,
    TeacherWorkloadProfile,
    TimetablePublication,
)
from ..permissions import SUPPORT, admin_program_ids, has_role, is_superuser


def _ensure_report_admin(user) -> None:
    if not (is_superuser(user) or has_role(user, ADMIN_ROLES)):
        raise PermissionDeniedError("Les rapports sont reserves aux responsables pedagogiques (N1, N2, N3).")


def _ensure_report_reader(user) -> None:
    """CDC §3, matrice RBAC : A3 (support ATS) a un acces lecture seule (◎)
    aux editions (D-01 a D-04), contrairement aux tableaux de bord (TB-xx,
    reserves a N1/N2/N3 : voir ``_ensure_report_admin``)."""
    if not (is_superuser(user) or has_role(user, (*ADMIN_ROLES, SUPPORT))):
        raise PermissionDeniedError("Les editions sont reservees aux responsables pedagogiques (N1, N2, N3) et au support (A3).")


def _scope(user):
    """``None`` = portee globale ; sinon ensemble de parcours (vide = aucun).

    A3 (support ATS) lit les editions sans perimetre restreint, comme l'EDT
    (cf. ``permissions.visible_sessions``) : ``admin_program_ids`` ignore ce
    role (reserve a N1/N2/N3) et renverrait un ensemble vide, ce qui viderait
    silencieusement les editions D-01/D-02/D-04 au lieu de les montrer.
    """
    if has_role(user, (SUPPORT,)):
        return None
    return admin_program_ids(user)


def _period(date_from: date, date_to: date) -> None:
    if date_to < date_from:
        raise ValidationError({"date_to": ["La fin de periode precede son debut."]})
    if (date_to - date_from).days > 366:
        raise ValidationError({"date_to": ["Le rapport est limite a une annee."]})


def _working_days(date_from: date, date_to: date) -> int:
    count = 0
    day = date_from
    while day <= date_to:
        if day.weekday() in WORKING_WEEKDAYS:
            count += 1
        day += timedelta(days=1)
    return count


def _hours(start: time, end: time) -> float:
    return (datetime.combine(date.today(), end) - datetime.combine(date.today(), start)).total_seconds() / 3600


def _sessions(user, date_from: date, date_to: date):
    queryset = ScheduleSession.objects.filter(
        status__in=BLOCKING_STATUSES, date__gte=date_from, date__lte=date_to
    ).select_related("room", "teacher", "module", "program__department")
    scope = _scope(user)
    if scope is not None:
        queryset = queryset.filter(program_id__in=scope)
    return queryset


# --------------------------------------------------------------------------- TB-04 / M5
def room_occupancy(*, user, date_from: date, date_to: date, department_id=None, reader_only=False) -> dict:
    """TB-04 (tableau de bord) / D-04 (edition PDF) : taux d'occupation des
    salles du perimetre.

    ``reader_only=True`` : appele depuis l'edition D-04 (``occupancy_pdf``),
    ouverte en lecture seule a A3 (CDC §3, ◎ sur les editions) ; par defaut
    (tableau de bord TB-04), seuls N1/N2/N3 y ont acces (✗ pour A3).

    L'offre horaire est proportionnelle aux jours ouvrables (dimanche-jeudi) de
    la periode : 6 creneaux x 1,5 h par jour et par salle.
    """
    (_ensure_report_reader if reader_only else _ensure_report_admin)(user)
    _period(date_from, date_to)
    rooms = Room.objects.select_related("faculty", "department").order_by("code")
    scope = _scope(user)
    if scope is not None:
        programs = Program.objects.filter(pk__in=scope).select_related("department__faculty")
        department_ids = {item.department_id for item in programs}
        faculty_ids = {item.department.faculty_id for item in programs}
        rooms = rooms.filter(Q(department_id__in=department_ids) | Q(faculty_id__in=faculty_ids))
    if department_id:
        rooms = rooms.filter(department_id=department_id)
    sessions = _sessions(user, date_from, date_to)
    booked: dict[int, float] = {}
    counts: dict[int, int] = {}
    for session in sessions:
        booked[session.room_id] = booked.get(session.room_id, 0.0) + _hours(session.start_time, session.end_time)
        counts[session.room_id] = counts.get(session.room_id, 0) + 1
    offer = _working_days(date_from, date_to) * ROOM_WEEKLY_OFFER_HOURS / 5
    results = []
    for room in rooms:
        hours = round(booked.get(room.pk, 0.0), 2)
        results.append(
            {
                "room_id": room.pk,
                "code": room.code,
                "name": room.name,
                "kind": room.kind,
                "capacity": room.capacity,
                "department": room.department.code if room.department else "",
                "session_count": counts.get(room.pk, 0),
                "booked_hours": hours,
                "offer_hours": round(offer, 2),
                "occupancy_pct": round(100 * hours / offer, 1) if offer else 0.0,
            }
        )
    return {
        "date_from": date_from.isoformat(),
        "date_to": date_to.isoformat(),
        "working_days": _working_days(date_from, date_to),
        "count": len(results),
        "results": results,
    }


# --------------------------------------------------------------------------- M5 / RG-15
def _profile(teacher_id: int) -> TeacherWorkloadProfile | None:
    return TeacherWorkloadProfile.objects.filter(teacher_id=teacher_id).first()


def teacher_workload(*, user, date_from: date, date_to: date) -> dict:
    """M5 : charge hebdomadaire (CM, TD, TP, ponderation, total, reference, ecart).

    RG-15 : ``(CM + TD x poids_TD + TP x poids_TP) x 1,5`` sur la semaine.
    La periode demandee est ramenee a une moyenne hebdomadaire (jours ouvrables).
    """
    _ensure_report_admin(user)
    _period(date_from, date_to)
    sessions = _sessions(user, date_from, date_to)
    per_teacher: dict[int, dict] = {}
    for session in sessions:
        row = per_teacher.setdefault(
            session.teacher_id,
            {
                "teacher_id": session.teacher_id,
                "teacher": session.teacher.nom_complet or session.teacher.matricule,
                "CM": 0, "TD": 0, "TP": 0,
                "_sessions": [],
                "_first_department_id": session.program.department_id,
                "_first_academic_year_id": session.academic_year_id,
            },
        )
        if session.session_type in row:
            row[session.session_type] += 1
        row["_sessions"].append(session)
    days = _working_days(date_from, date_to)
    weeks = max(days / 5, 1 / 5)
    results = []
    for row in per_teacher.values():
        profile = _profile(row["teacher_id"])
        grade = profile.grade if profile else ""
        if profile:
            reference = float(profile.weekly_reference)
        else:
            reference = effective_grade_reference(
                row["_first_department_id"], row["_first_academic_year_id"]
            ).get(grade, 10.0)
        # RG-15 : chaque seance est ponderee par les ponderations TD/TP de son
        # **propre** departement (un enseignant peut intervenir dans deux
        # departements aux ponderations differentes, cf. CDC §7).
        weighted = sum(
            effective_weights(item.program.department_id, item.academic_year_id)[item.session_type]
            for item in row["_sessions"]
        )
        total = round(weighted * WORKLOAD_HOUR_FACTOR / weeks, 2)
        difference = round(total - reference, 2)
        public_row = {key: value for key, value in row.items() if not key.startswith("_")}
        results.append(
            {
                **public_row,
                "grade": grade,
                "grade_label": profile.get_grade_display() if profile else "Non renseigne",
                "is_vacataire": profile.is_vacataire if profile else False,
                "weighted_sessions": round(weighted / weeks, 2),
                "total_hours": total,
                "reference_hours": reference,
                "difference_hours": difference,
                "status": "OVERLOAD" if difference > 0 else ("UNDERLOAD" if difference < 0 else "BALANCED"),
            }
        )
    results.sort(key=lambda item: (-item["difference_hours"], item["teacher"]))
    scopes = {(row["_first_department_id"], row["_first_academic_year_id"]) for row in per_teacher.values()}
    weight_configs = {tuple(sorted(effective_weights(dep, year).items())) for dep, year in scopes} or {
        tuple(sorted(effective_weights(None, None).items()))
    }
    uniform_weights = dict(next(iter(weight_configs))) if len(weight_configs) == 1 else dict(WORKLOAD_WEIGHTS)
    return {
        "date_from": date_from.isoformat(),
        "date_to": date_to.isoformat(),
        "weeks": round(weeks, 2),
        "weights": uniform_weights,
        "weights_vary_by_department": len(weight_configs) > 1,
        "hour_factor": WORKLOAD_HOUR_FACTOR,
        "count": len(results),
        "results": results,
    }


# --------------------------------------------------------------------------- TB-05
def faculty_comparison(*, user, date_from: date, date_to: date) -> dict:
    """TB-05 : comparaison des departements du perimetre (N2 faculte, N3 global)."""
    _ensure_report_admin(user)
    _period(date_from, date_to)
    scope = _scope(user)
    departments = Department.objects.select_related("faculty").order_by("faculty__code", "code")
    if scope is not None:
        departments = departments.filter(programs__id__in=scope).distinct()
    sessions = list(_sessions(user, date_from, date_to))
    absences = TeacherAbsence.objects.filter(status__in=OPEN_ABSENCE_STATUSES)
    if scope is not None:
        absences = absences.filter(session__program_id__in=scope)
    rows = []
    for department in departments:
        dept_sessions = [item for item in sessions if item.program.department_id == department.pk]
        room_ids = {item.room_id for item in dept_sessions}
        rooms = Room.objects.filter(Q(department=department) | Q(pk__in=room_ids))
        offer = _working_days(date_from, date_to) * ROOM_WEEKLY_OFFER_HOURS / 5
        hours = sum(_hours(item.start_time, item.end_time) for item in dept_sessions)
        rows.append(
            {
                "department_id": department.pk,
                "department": department.code,
                "faculty": department.faculty.code,
                "program_count": Program.objects.filter(department=department).count(),
                "student_count": StudentEnrollment.objects.filter(
                    program__department=department, status=StudentEnrollment.Status.ACTIVE
                ).count(),
                "session_count": len(dept_sessions),
                "teacher_count": len({item.teacher_id for item in dept_sessions}),
                "room_count": rooms.count(),
                "booked_hours": round(hours, 2),
                "occupancy_pct": round(100 * hours / (offer * rooms.count()), 1) if offer and rooms.count() else 0.0,
                "open_absences": absences.filter(session__program__department=department).count(),
                "cancelled_sessions": ScheduleSession.objects.filter(
                    program__department=department,
                    status=SessionStatus.CANCELLED,
                    date__gte=date_from,
                    date__lte=date_to,
                ).count(),
            }
        )
    return {"date_from": date_from.isoformat(), "date_to": date_to.isoformat(), "count": len(rows), "results": rows}


# --------------------------------------------------------------------------- M5 PDF
def _pdf(title: str, lines: list[str]) -> bytes:
    from attendance.services.pdf import build

    return build(title, lines)


def _session_line(session: ScheduleSession) -> str:
    return (
        f"{session.date:%d/%m/%Y}  {session.start_time:%H:%M}-{session.end_time:%H:%M}  "
        f"{session.module.name} ({session.session_type})  salle {session.room.code}  "
        f"{session.teacher.nom_complet or session.teacher.matricule}  {_groupe_court(session)}"
    )


#: Jours de la semaine universitaire (RG-01), dans l'ordre de ``WORKING_WEEKDAYS``.
GRILLE_JOURS = ("Dimanche", "Lundi", "Mardi", "Mercredi", "Jeudi")
JOURS_FR = ("Lundi", "Mardi", "Mercredi", "Jeudi", "Vendredi", "Samedi", "Dimanche")
#: Largeurs (caracteres, police a chasse fixe) : 12 + 5 x 18 = 102 colonnes,
#: soit ~490 pt en Courier 8 pt, dans la largeur utile A4 (503 pt).
COLONNE_CRENEAU = 12
CELLULE = 18


def _jour(day: date) -> str:
    """Nom du jour en francais, independant de la locale du serveur."""
    return JOURS_FR[day.weekday()]


def _groupe_court(session) -> str:
    texte = f"{session.program.code} N{session.level}"
    if getattr(session, "group_label", ""):
        texte += f" {session.group_label}"
    return texte


def _decouper(texte: str, largeur: int) -> list[str]:
    """Coupe ``texte`` en lignes de ``largeur`` caracteres au plus (mots entiers si possible)."""
    lignes: list[str] = []
    courante = ""
    for mot in texte.split():
        while len(mot) > largeur:
            if courante:
                lignes.append(courante)
                courante = ""
            lignes.append(mot[:largeur])
            mot = mot[largeur:]
        candidat = f"{courante} {mot}" if courante else mot
        if len(candidat) <= largeur:
            courante = candidat
        else:
            lignes.append(courante)
            courante = mot
    if courante:
        lignes.append(courante)
    return lignes


def _contenu_cellule(seance: ScheduleSession, *, avec_groupe: bool) -> tuple[str, ...]:
    """Contenu d'une cellule : matiere + type, (groupe), salle."""
    contenu = [f"{seance.module.code} {seance.session_type}"]
    if avec_groupe:
        contenu.append(_groupe_court(seance))
    contenu.append(seance.room.code)
    return tuple(contenu)


def _grille(seances: list[ScheduleSession], creneaux: list[tuple[str, str]], *, avec_groupe: bool = False) -> list[str]:
    """Grille hebdomadaire (D-01 par section/groupe, D-03 par enseignant).

    Lignes = creneaux officiels, colonnes = dimanche -> jeudi. Une seance qui
    se repete chaque semaine de la periode n'apparait qu'une fois (semaine
    type). Les lignes sont des ``Preformatted`` : le PDF les rend en police a
    chasse fixe, sans fusionner les espaces, ce qui aligne les colonnes.
    """
    from attendance.services.pdf import Preformatted

    largeur = COLONNE_CRENEAU + CELLULE * len(GRILLE_JOURS)
    separateur = Preformatted("-" * largeur)
    lignes = [
        Preformatted(
            "Creneau".ljust(COLONNE_CRENEAU)
            + "".join(jour.ljust(CELLULE) for jour in GRILLE_JOURS)
        ),
        separateur,
    ]
    for debut, fin in creneaux:
        colonnes: list[list[str]] = []
        for weekday in WORKING_WEEKDAYS:
            contenus = sorted(
                {
                    _contenu_cellule(seance, avec_groupe=avec_groupe)
                    for seance in seances
                    if seance.date.weekday() == weekday and seance.start_time.strftime("%H:%M") == debut
                }
            )
            texte: list[str] = []
            for index, contenu in enumerate(contenus):
                if index:
                    texte.append("+")
                for morceau in contenu:
                    texte.extend(_decouper(morceau, CELLULE - 1))
            colonnes.append(texte or ["-"])
        hauteur = max(len(colonne) for colonne in colonnes)
        for rang in range(hauteur):
            entete = f"{debut}-{fin}" if rang == 0 else ""
            lignes.append(
                Preformatted(
                    entete.ljust(COLONNE_CRENEAU)
                    + "".join(
                        (colonne[rang] if rang < len(colonne) else "").ljust(CELLULE)
                        for colonne in colonnes
                    )
                )
            )
        lignes.append(separateur)
    return lignes


def _entete_groupe(programme: str, niveau: int, groupe: str) -> str:
    if groupe:
        return f"{programme} N{niveau} - groupe {groupe}"
    return f"{programme} N{niveau} - promotion entiere"


def _entete_etablissement(departement: Department | None) -> list[str]:
    """En-tete de l'universite et du departement (CDC M5)."""
    universite = getattr(settings, "UNIVERSITY_NAME", "") or "Universite"
    if departement is None:
        return [universite]
    return [
        universite,
        f"Faculte : {departement.faculty.name} - Departement : {departement.code} {departement.name}",
    ]


def _departement_unique(departements) -> Department | None:
    ids = {item for item in departements if item}
    if len(ids) != 1:
        return None
    return Department.objects.select_related("faculty").filter(pk=ids.pop()).first()


def _derniere_publication(semestre) -> TimetablePublication | None:
    return (
        TimetablePublication.objects.filter(semester=semestre, status=PublicationStatus.PUBLISHED)
        .order_by("-decided_at", "-pk")
        .first()
    )


def timetable_lines(
    *,
    user,
    date_from: date,
    date_to: date,
    program_id=None,
    teacher_id=None,
    semester_id=None,
    academic_year_id=None,
    department_id=None,
    level=None,
    group_label=None,
) -> tuple[str, list[str]]:
    """D-01 (par specialite) / D-03 (par enseignant) : lignes du PDF.

    Seules les seances **publiees** sont editees (« conforme a l'EDT publie »).
    D-01 presente une grille par section (promotion entiere) et par groupe ;
    D-03 une grille de la semaine avec matiere, type, groupe et salle.
    """
    _ensure_report_reader(user)
    _period(date_from, date_to)
    requete = _sessions(user, date_from, date_to).filter(status=SessionStatus.PUBLISHED)
    title = "Emploi du temps"
    program = None
    if program_id:
        program = Program.objects.select_related("department__faculty").filter(pk=program_id).first()
        if program is None:
            raise ValidationError({"program": ["Parcours introuvable."]})
        scope = _scope(user)
        if scope is not None and program.pk not in scope:
            raise PermissionDeniedError("Ce parcours ne fait pas partie de votre perimetre.")
        requete = requete.filter(program_id=program_id)
        title = f"Emploi du temps - {program.code} {program.name}"
    teacher = None
    if teacher_id:
        teacher = get_user_model().objects.filter(pk=teacher_id).first()
        if teacher is None:
            raise ValidationError({"teacher": ["Enseignant introuvable."]})
        requete = requete.filter(teacher_id=teacher_id)
        if not program_id:
            title = f"Emploi du temps - {teacher.nom_complet or teacher.matricule}"
    if department_id:
        requete = requete.filter(program__department_id=department_id)
    if academic_year_id:
        requete = requete.filter(academic_year_id=academic_year_id)
    if semester_id:
        requete = requete.filter(semester_id=semester_id)
    if level is not None:
        requete = requete.filter(level=level)
    if group_label is not None:
        requete = requete.filter(group_label=group_label)
    seances = list(
        requete.select_related("semester__academic_year", "program__department", "room", "module", "teacher")
        .order_by("level", "group_label", "date", "start_time")
    )

    if program is not None:
        departement = program.department
    elif department_id:
        departement = _departement_unique([department_id])
    else:
        departement = _departement_unique(seance.program.department_id for seance in seances)
    lines = _entete_etablissement(departement)
    if program is not None:
        lines.append(f"Specialite : {program.code} - {program.name}")
    if teacher is not None:
        lines.append(f"Enseignant : {teacher.nom_complet or teacher.matricule}")
    lines.append(f"Periode : {date_from:%d/%m/%Y} - {date_to:%d/%m/%Y}")

    if semester_id:
        semestres = list(Semester.objects.filter(pk=semester_id).select_related("academic_year"))
    else:
        semestres = sorted({seance.semester for seance in seances}, key=lambda item: (item.academic_year_id, item.number, item.pk))
    for semestre in semestres:
        ligne = f"Semestre : {semestre.label or f'S{semestre.number}'} - annee {semestre.academic_year.label}"
        publication = _derniere_publication(semestre)
        if publication is not None and publication.decided_at is not None:
            ligne += (
                f" - Publication n°{publication.pk} du "
                f"{timezone.localtime(publication.decided_at):%d/%m/%Y %H:%M}"
            )
        else:
            # Seances publiees sans demande enregistree (ex. jeu de donnees) :
            # on donne la date de publication portee par les seances elles-memes.
            publiee_le = (
                ScheduleSession.objects.filter(semester=semestre, status=SessionStatus.PUBLISHED)
                .exclude(published_at=None)
                .order_by("-published_at")
                .values_list("published_at", flat=True)
                .first()
            )
            if publiee_le is not None:
                ligne += f" - publie le {timezone.localtime(publiee_le):%d/%m/%Y %H:%M}"
            else:
                ligne += " - aucune publication enregistree"
        lines.append(ligne)
    lines.append(f"Edite le {timezone.localtime():%d/%m/%Y %H:%M}")
    lines.append("-")

    # Grille du departement (RG-02), Ramadan si la periode y commence.
    reference = seances[0].date if seances else date_from
    grille_annee_id = seances[0].academic_year_id if seances else academic_year_id
    creneaux = [
        (slot["start"], slot["end"])
        for slot in slot_grid(reference, grille_annee_id, departement.pk if departement else None)
    ]
    debuts = {debut for debut, _fin in creneaux}
    dans_grille = [
        seance for seance in seances
        if seance.date.weekday() in WORKING_WEEKDAYS and seance.start_time.strftime("%H:%M") in debuts
    ]
    ids_grille = {seance.pk for seance in dans_grille}
    hors_grille = [seance for seance in seances if seance.pk not in ids_grille]

    if not seances:
        lines.append("Aucune seance publiee sur la periode.")
    elif teacher is not None and program is None:
        lines.append(f"Grille de la semaine - {len(seances)} seance(s)")
        lines.extend(_grille(dans_grille, creneaux, avec_groupe=True))
    else:
        groupes: dict[tuple[str, int, str], list[ScheduleSession]] = {}
        for seance in dans_grille:
            groupes.setdefault((seance.program.code, seance.level, seance.group_label), []).append(seance)
        for (code, niveau, groupe), lot in sorted(groupes.items()):
            lines.append("")
            lines.append(_entete_groupe(code, niveau, groupe))
            lines.extend(_grille(lot, creneaux, avec_groupe=teacher is not None))

    if seances:
        matieres = sorted({(seance.module.code, seance.module.name) for seance in seances})
        lines.append("")
        lines.append("Matieres : " + " ; ".join(f"{code} = {nom}" for code, nom in matieres))

    if hors_grille:
        lines.append("")
        lines.append("Seances hors grille :")
        lines.extend(_session_line(seance) for seance in hors_grille[:200])

    lines.extend(["-", f"{len(seances)} seance(s) publiee(s)."])
    return title, lines


def timetable_pdf(
    *,
    user,
    date_from: date,
    date_to: date,
    program_id=None,
    teacher_id=None,
    semester_id=None,
    academic_year_id=None,
    department_id=None,
    level=None,
    group_label=None,
) -> tuple[str, bytes]:
    """M5 / D-01 : emploi du temps PDF par specialite (publie) ou enseignant."""
    title, lines = timetable_lines(
        user=user,
        date_from=date_from,
        date_to=date_to,
        program_id=program_id,
        teacher_id=teacher_id,
        semester_id=semester_id,
        academic_year_id=academic_year_id,
        department_id=department_id,
        level=level,
        group_label=group_label,
    )
    return title, _pdf(title, lines)


def occupancy_pdf(*, user, date_from: date, date_to: date) -> tuple[str, bytes]:
    data = room_occupancy(user=user, date_from=date_from, date_to=date_to, reader_only=True)
    title = "Plan d'occupation des salles"
    lines = [
        f"Periode : {date_from:%d/%m/%Y} - {date_to:%d/%m/%Y} ({data['working_days']} jour(s) ouvrable(s))",
        "-",
    ]
    for row in data["results"]:
        lines.append(
            f"{row['code']} ({row['kind']}, {row['capacity']} pl., dep. {row['department'] or 'commun'}) : "
            f"{row['session_count']} seance(s), {row['booked_hours']} h / {row['offer_hours']} h "
            f"soit {row['occupancy_pct']} % d'occupation."
        )
    if not data["results"]:
        lines.append("Aucune salle dans le perimetre.")
    return title, _pdf(title, lines)


def workload_pdf(*, user, date_from: date, date_to: date) -> tuple[str, bytes]:
    data = teacher_workload(user=user, date_from=date_from, date_to=date_to)
    title = "Rapport hebdomadaire de charge enseignante"
    lines = [
        f"Periode : {date_from:%d/%m/%Y} - {date_to:%d/%m/%Y} ({data['weeks']} semaine(s))",
        f"Formule (RG-15) : (CM + TD x {data['weights']['TD']} + TP x {data['weights']['TP']}) x {data['hour_factor']} h",
        "-",
    ]
    for row in data["results"]:
        lines.append(
            f"{row['teacher']} ({row['grade_label']}) : CM {row['CM']}, TD {row['TD']}, TP {row['TP']} "
            f"-> {row['total_hours']} h/semaine ; reference {row['reference_hours']} h ; "
            f"ecart {row['difference_hours']:+} h ({row['status']})."
        )
    if not data["results"]:
        lines.append("Aucune seance sur la periode.")
    return title, _pdf(title, lines)

def exam_document(*, user, date_from=None, date_to=None, program_id=None, academic_year_id=None) -> tuple[str, list[str]]:
    """D-02 : planning des EMD **publies**, par specialite si ``program_id``.

    Chaque ligne porte la matiere, la date, le creneau, la salle et la section.
    Les surveillants ne sont pas modelises (E-12, bonus) : le document le dit
    au lieu d'inventer une affectation.
    """
    _ensure_report_reader(user)
    if date_from and date_to:
        _period(date_from, date_to)
    exams = ExamSession.objects.filter(status=SessionStatus.PUBLISHED).select_related(
        "module", "program__department", "room", "academic_year"
    )
    if academic_year_id:
        exams = exams.filter(academic_year_id=academic_year_id)
    scope = _scope(user)
    if scope is not None:
        exams = exams.filter(program_id__in=scope)
    title = "Planning des examens (EMD)"
    program = None
    if program_id:
        program = Program.objects.select_related("department__faculty").filter(pk=program_id).first()
        if program is None:
            raise ValidationError({"program": ["Parcours introuvable."]})
        if scope is not None and program.pk not in scope:
            raise PermissionDeniedError("Ce parcours ne fait pas partie de votre perimetre.")
        exams = exams.filter(program_id=program_id)
        title = f"Planning des examens - {program.code} {program.name}"
    if date_from:
        exams = exams.filter(date__gte=date_from)
    if date_to:
        exams = exams.filter(date__lte=date_to)
    exams = list(exams.order_by("date", "start_time", "program__code")[:2000])

    if program is not None:
        departement = program.department
    else:
        departement = _departement_unique(exam.program.department_id for exam in exams)
    lines = _entete_etablissement(departement)
    if program is not None:
        lines.append(f"Specialite : {program.code} - {program.name}")
    if date_from and date_to:
        lines.append(f"Periode : {date_from:%d/%m/%Y} - {date_to:%d/%m/%Y}")
    elif date_from:
        lines.append(f"A partir du {date_from:%d/%m/%Y}")
    elif date_to:
        lines.append(f"Jusqu'au {date_to:%d/%m/%Y}")
    lines.append(f"Edite le {timezone.localtime():%d/%m/%Y %H:%M}")
    lines.append("-")
    if not exams:
        lines.append("Aucun examen publie sur la periode.")
    current = None
    for exam in exams:
        if exam.date != current:
            current = exam.date
            lines.extend(["", f"{_jour(current)} {current:%d/%m/%Y}"])
        lines.append(
            f"{exam.start_time:%H:%M}-{exam.end_time:%H:%M}  {exam.module.code} - {exam.module.name}  "
            f"salle {exam.room.code}  section {exam.program.code} N{exam.level}"
        )
    lines.extend(
        [
            "-",
            f"{len(exams)} examen(s) publie(s).",
            "Surveillants : affectation non geree par l'application (E-12, bonus).",
        ]
    )
    return title, lines


def exam_pdf(*, user, date_from=None, date_to=None, program_id=None, academic_year_id=None) -> tuple[str, bytes]:
    """D-02 : PDF du planning des EMD publies."""
    title, lines = exam_document(
        user=user,
        date_from=date_from,
        date_to=date_to,
        program_id=program_id,
        academic_year_id=academic_year_id,
    )
    return title, _pdf(title, lines)

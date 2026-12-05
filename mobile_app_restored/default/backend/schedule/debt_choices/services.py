"""CDC RG-21 / E-10 : choix de l'etudiant endette en cas de chevauchement.

L'etudiant en dette reste rattache a sa cohorte d'origine (``original_program``,
``original_level``) et suit, en plus, le module en dette dans un groupe
(``DebtEnrollment.group_label``). Quand une seance datee du module en dette
chevauche (meme jour, memes horaires reels) une seance de sa cohorte
d'origine, RG-21 impose un choix explicite : lequel des deux il suit. Ce
module ne reinvente pas la detection de chevauchement : elle reutilise la
meme forme de requete que ``conflict_detection._debt_overlap`` (avertissement
a la creation), mais a l'echelle de toute l'inscription en dette, pour lister
les choix a faire et les exposer a l'API / au roster de presence.
"""
from __future__ import annotations

from academic_structure.models import DebtEnrollment
from authorization.services import has_any_role
from core.exceptions import PermissionDeniedError
from django.db.models import Q
from notifications.services import notify
from rest_framework.exceptions import ValidationError

from .. import events
from ..constants import ADMIN_ROLES, BLOCKING_STATUSES
from ..models import DebtSessionChoice, ScheduleSession


def _is_owner_or_admin(actor, debt: DebtEnrollment) -> bool:
    if getattr(actor, "is_superuser", False):
        return True
    if actor.pk == debt.student_id:
        return True
    department = debt.module.teaching_unit.program.department
    return has_any_role(actor, ADMIN_ROLES, department=department, faculty=department.faculty)


def ensure_can_view(actor, debt: DebtEnrollment) -> None:
    if not _is_owner_or_admin(actor, debt):
        raise PermissionDeniedError("Cette inscription en dette ne vous concerne pas.")


def ensure_can_choose(actor, debt: DebtEnrollment) -> None:
    """RG-21 : « l'etudiant choisit » ; un chef de son perimetre peut choisir a sa place."""
    if not _is_owner_or_admin(actor, debt):
        raise PermissionDeniedError("Cette inscription en dette ne vous concerne pas.")


def same_slot(a: ScheduleSession, b: ScheduleSession) -> bool:
    """Meme jour de semaine et memes horaires reels (independant de la date et de la grille)."""
    return a.date.weekday() == b.date.weekday() and a.start_time == b.start_time and a.end_time == b.end_time


def _debt_sessions(debt: DebtEnrollment):
    queryset = ScheduleSession.objects.filter(
        module_id=debt.module_id, academic_year_id=debt.academic_year_id, status__in=BLOCKING_STATUSES
    ).select_related("program", "room", "teacher")
    if debt.group_label:
        queryset = queryset.filter(group_label=debt.group_label)
    return queryset.order_by("date", "start_time")


def _home_sessions(debt: DebtEnrollment):
    """Seances de la cohorte d'origine : filtrees par sous-groupe quand il est
    connu (``original_group_label``), sinon toute la promotion (degradee mais
    pas fausse — une seance de promotion entiere concerne aussi l'etudiant)."""
    queryset = ScheduleSession.objects.filter(
        program_id=debt.original_program_id,
        level=debt.original_level,
        academic_year_id=debt.academic_year_id,
        status__in=BLOCKING_STATUSES,
    ).exclude(module_id=debt.module_id).select_related("program", "room", "teacher")
    if debt.original_group_label:
        queryset = queryset.filter(Q(group_label="") | Q(group_label=debt.original_group_label))
    return queryset


def conflicts(debt: DebtEnrollment) -> list[dict]:
    """RG-21 : paires (seance en dette, seance d'origine) qui se chevauchent.

    Dedupliquees par creneau hebdomadaire (jour + horaires) : une serie de 14
    seances datees identiques ne produit qu'un seul choix a faire, comme
    l'exige E-10 (le choix n'est pas repete chaque semaine).
    """
    seen: dict[tuple, dict] = {}
    for debt_session in _debt_sessions(debt):
        clashing = _home_sessions(debt).filter(
            date=debt_session.date,
            start_time__lt=debt_session.end_time,
            end_time__gt=debt_session.start_time,
        )
        for home_session in clashing:
            key = (
                debt_session.date.weekday(),
                debt_session.start_time,
                debt_session.end_time,
                home_session.module_id,
            )
            if key in seen:
                continue
            seen[key] = {
                "debt_session": debt_session,
                "home_session": home_session,
            }
    return list(seen.values())


def eligible_sessions(debt: DebtEnrollment) -> list[ScheduleSession]:
    """Seances parmi lesquelles l'etudiant peut choisir (les deux cotes de chaque conflit)."""
    sessions: dict[int, ScheduleSession] = {}
    for pair in conflicts(debt):
        sessions[pair["debt_session"].pk] = pair["debt_session"]
        sessions[pair["home_session"].pk] = pair["home_session"]
    return sorted(sessions.values(), key=lambda item: (item.date, item.start_time))


def choice_for_slot(debt: DebtEnrollment, weekday: int, start_time, end_time) -> DebtSessionChoice | None:
    """Choix enregistre pour CE chevauchement precis (une inscription en dette
    peut avoir plusieurs creneaux de conflit distincts, ex. grille normale et
    grille Ramadan : chacun a son propre choix, independant des autres)."""
    return DebtSessionChoice.objects.filter(
        debt_enrollment=debt,
        conflict_weekday=weekday,
        conflict_start_time=start_time,
        conflict_end_time=end_time,
    ).select_related("chosen_session").first()


def payload(debt: DebtEnrollment) -> dict:
    pairs = conflicts(debt)
    conflict_items = []
    for pair in pairs:
        debt_session = pair["debt_session"]
        choice = choice_for_slot(debt, debt_session.date.weekday(), debt_session.start_time, debt_session.end_time)
        conflict_items.append(
            {
                "debt_session": debt_session.pk,
                "home_session": pair["home_session"].pk,
                "weekday": debt_session.date.weekday(),
                "start_time": debt_session.start_time.strftime("%H:%M"),
                "end_time": debt_session.end_time.strftime("%H:%M"),
                "debt_module": debt.module_id,
                "home_module": pair["home_session"].module_id,
                "chosen_session": choice.chosen_session_id if choice else None,
            }
        )
    return {
        "debt_enrollment": debt.pk,
        "student_id": debt.student_id,
        "module": debt.module_id,
        "group_label": debt.group_label,
        "has_conflicts": bool(pairs),
        "conflicts": conflict_items,
    }


def choose(*, actor, debt: DebtEnrollment, session_id: int, request=None) -> DebtSessionChoice:
    """RG-21 : enregistre la seance suivie par l'etudiant pour un chevauchement donne.

    ``session_id`` doit etre l'un des deux cotes d'un conflit **reel** de
    cette inscription : impossible de « choisir » une seance arbitraire, ni
    celle d'un autre etudiant (le choix est toujours celui d'une inscription
    en dette precise, jamais d'une seance seule).
    """
    ensure_can_choose(actor, debt)
    pairs = conflicts(debt)
    if not pairs:
        raise ValidationError(
            {"session": ["Aucun chevauchement ne concerne cette inscription en dette : rien a choisir."]}
        )
    matching = None
    for pair in pairs:
        if pair["debt_session"].pk == session_id:
            matching = pair["debt_session"]
        elif pair["home_session"].pk == session_id:
            matching = pair["home_session"]
        if matching is not None:
            break
    if matching is None:
        raise ValidationError(
            {"session": ["Cette seance n'est pas l'une des deux seances en conflit pour cette dette."]}
        )

    debt_session = None
    for pair in pairs:
        if matching.pk in (pair["debt_session"].pk, pair["home_session"].pk):
            debt_session = pair["debt_session"]
            break
    weekday = debt_session.date.weekday()
    existing = choice_for_slot(debt, weekday, debt_session.start_time, debt_session.end_time)
    before = {"chosen_session": existing.chosen_session_id} if existing else None
    choice, _created = DebtSessionChoice.objects.update_or_create(
        debt_enrollment=debt,
        conflict_weekday=weekday,
        conflict_start_time=debt_session.start_time,
        conflict_end_time=debt_session.end_time,
        defaults={"chosen_session": matching, "created_by": actor},
    )
    events.audit(
        "debt_session_choice_set",
        actor=actor,
        target=choice,
        before=before,
        after={"chosen_session": matching.pk},
        request=request,
    )
    _notify_choice(debt, matching)
    return choice


def _notify_choice(debt: DebtEnrollment, chosen: ScheduleSession) -> None:
    department = debt.module.teaching_unit.program.department
    label = f"{chosen.module.name} ({chosen.get_session_type_display()}) le {chosen.date:%d/%m/%Y} {chosen.start_time:%H:%M}"
    notify(
        recipient=debt.student,
        title="Choix de seance (dette) enregistre",
        message=f"Vous suivrez : {label}.",
        category="academique",
        dedup_key=f"debt-choice-{debt.pk}-{chosen.pk}",
    )
    if chosen.teacher_id:
        notify(
            recipient=chosen.teacher,
            title="Choix d'un etudiant en dette",
            message=f"{debt.student.nom_complet or debt.student.matricule} suivra votre seance « {label} ».",
            category="academique",
            dedup_key=f"debt-choice-teacher-{debt.pk}-{chosen.pk}",
        )
    events.notify_program_admins(
        debt.module.teaching_unit.program,
        title="Choix de seance (dette) enregistre",
        message=f"{debt.student.nom_complet or debt.student.matricule} : {label}.",
        dedup=f"debt-choice-admins-{debt.pk}-{chosen.pk}",
    )


def is_attending(debt: DebtEnrollment, session: ScheduleSession) -> bool:
    """L'etudiant suit-il ``session`` (une seance du module en dette) ?

    Vrai sauf s'il a choisi, pour CE creneau hebdomadaire precis (une dette
    peut avoir plusieurs conflits distincts, ex. grille normale et Ramadan,
    chacun choisi independamment), de suivre sa cohorte d'origine a la place."""
    if session.module_id != debt.module_id:
        return False
    if debt.group_label and session.group_label != debt.group_label:
        return False
    choice = choice_for_slot(debt, session.date.weekday(), session.start_time, session.end_time)
    if choice is None:
        return True
    return choice.chosen_session.module_id == debt.module_id


def is_skipping_home(debt: DebtEnrollment, session: ScheduleSession) -> bool:
    """L'etudiant sera-t-il absent de ``session`` (sa cohorte d'origine) car il
    a choisi de suivre la dette a la place, sur ce creneau ?

    ``session`` est une seance de la cohorte d'origine : son propre horaire
    peut differer de celui du module en dette (chevauchement partiel), donc
    le creneau de conflit a interroger est celui du cote « dette » de la
    paire qu'elle chevauche, pas le sien propre."""
    if session.program_id != debt.original_program_id or session.level != debt.original_level:
        return False
    for pair in conflicts(debt):
        if not same_slot(pair["home_session"], session):
            continue
        debt_session = pair["debt_session"]
        choice = choice_for_slot(debt, debt_session.date.weekday(), debt_session.start_time, debt_session.end_time)
        if choice is not None and choice.chosen_session.module_id == debt.module_id:
            return True
    return False


def students_skipping(session: ScheduleSession) -> set[int]:
    """Etudiants en dette qui sautent ``session`` (leur cohorte d'origine) ce
    creneau-la, car ils suivent la dette a la place (RG-21)."""
    debts = DebtEnrollment.objects.filter(
        original_program_id=session.program_id,
        original_level=session.level,
        academic_year_id=session.academic_year_id,
    ).select_related("module__teaching_unit__program")
    return {debt.student_id for debt in debts if is_skipping_home(debt, session)}

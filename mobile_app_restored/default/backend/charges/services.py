"""Services M0 : campagnes de voeux, propositions et confirmation des charges.

Toute ecriture metier est validee ici (role, portee, fenetre de campagne,
nombre de voeux, eligibilite de la charge) puis journalisee (audit) et notifiee
au socle P1. La confirmation cree l'affectation P1 ``TeachingAssignment`` qui
alimente M1 : aucun systeme parallele.
"""
from __future__ import annotations

from datetime import datetime, timedelta

from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from academic_structure.models import TeachingAssignment
from authorization.models import UserRole
from authorization.services import has_any_role
from core.exceptions import ConflictError, PermissionDeniedError
from notifications.services import notify, notify_many

from schedule.constants import ADMIN_ROLES, DEFAULT_WEEKLY_REFERENCE, TEACHER, WORKLOAD_HOUR_FACTOR, SessionType
from schedule.department_settings.services import effective_weights
from schedule.models import TeacherWorkloadProfile

from .models import (
    CampaignStatus,
    ChargeProposal,
    ProposalSource,
    ProposalStatus,
    TeacherWish,
    TeachingNeed,
    WishCampaign,
    WishChoice,
    WishStatus,
)

User = get_user_model()

WEEKDAY_LABELS = ("Lundi", "Mardi", "Mercredi", "Jeudi", "Vendredi", "Samedi", "Dimanche")
MIN_CHOICES = 3
REMINDER_WINDOW_DAYS = 2


# --------------------------------------------------------------------------- utilitaires
def log(action: str, *, actor, target, before=None, after=None, reason: str = "", request=None, **metadata):
    from audit.services import log_event

    return log_event(
        action=f"charges.{action}", actor=actor, target=target, before=before, after=after,
        reason=reason, metadata=metadata or None, request=request,
    )


def ensure_campaign_admin(actor, campaign: WishCampaign) -> None:
    """N1 du departement, N2 de la faculte, N3 ou superutilisateur."""
    if getattr(actor, "is_superuser", False):
        return
    allowed = has_any_role(
        actor,
        ADMIN_ROLES,
        department=campaign.department,
        faculty=campaign.department.faculty,
    )
    if not allowed:
        raise PermissionDeniedError("Cette campagne ne fait pas partie de votre perimetre.")


def is_vacataire(teacher) -> bool:
    profile = TeacherWorkloadProfile.objects.filter(teacher=teacher).first()
    return bool(profile and profile.is_vacataire)


def weekly_reference(teacher, department_id=None, academic_year_id=None) -> tuple[float, str]:
    """RG-18 : la charge de reference individuelle (``TeacherWorkloadProfile``,
    ajustable par N1) ; a defaut de profil, le defaut generique du CDC.

    ``department_id``/``academic_year_id`` sont acceptes pour uniformiser la
    signature avec ``teacher_load`` mais ne changent rien ici : sans profil,
    le grade de l'enseignant est inconnu, donc aucune valeur par grade ne
    s'applique (comportement inchange depuis avant le parametrage M0)."""
    profile = TeacherWorkloadProfile.objects.filter(teacher=teacher).first()
    if profile:
        return float(profile.weekly_reference), profile.get_grade_display()
    return DEFAULT_WEEKLY_REFERENCE, "Non renseigne"


def teacher_load(teacher_id: int, proposals, department_id=None, academic_year_id=None) -> dict:
    """RG-15 : (CM + TD x poids + TP x poids) x 1,5 h a partir des propositions."""
    from schedule.department_settings.services import effective_weights

    weights = effective_weights(department_id, academic_year_id)
    counts = {"CM": 0, "TD": 0, "TP": 0}
    for proposal in proposals:
        if proposal.teacher_id == teacher_id and proposal.session_type in counts:
            counts[proposal.session_type] += proposal.weekly_sessions
    weighted = sum(counts[kind] * weights[kind] for kind in counts)
    return {"CM": counts["CM"], "TD": counts["TD"], "TP": counts["TP"],
            "total_hours": round(weighted * WORKLOAD_HOUR_FACTOR, 2)}


def load_status(total_hours: float, reference: float) -> str:
    if total_hours > reference:
        return "OVERLOAD"
    if total_hours < reference:
        return "UNDERLOAD"
    return "BALANCED"


def department_teachers(department):
    """Enseignants A2 actifs rattaches au departement (ou a sa faculte / global)."""
    grants = UserRole.objects.filter(role__code=TEACHER, is_active=True).filter(
        Q(department=department)
        | Q(faculty=department.faculty)
        | Q(department__isnull=True, faculty__isnull=True, program__isnull=True)
        | Q(program__department=department)
    )
    return User.objects.filter(pk__in=grants.values_list("user_id", flat=True), is_active=True).distinct()


def _teacher_can_teach(teacher, module) -> bool:
    program = module.teaching_unit.program
    return has_any_role(
        teacher, (TEACHER,), program=program, department=program.department, faculty=program.department.faculty
    )


def _slot_set(department_id=None, academic_year_id=None) -> set[str]:
    from schedule.department_settings.services import GRID_NORMAL, GRID_RAMADAN, effective_slots

    official = {
        f"{start}-{end}" for start, end in effective_slots(department_id, academic_year_id, grid=GRID_NORMAL)
    } | {
        f"{start}-{end}" for start, end in effective_slots(department_id, academic_year_id, grid=GRID_RAMADAN)
    }
    return {f"{day} {slot}" for day in WEEKDAY_LABELS for slot in official}


def validate_slots(values, label: str, department_id=None, academic_year_id=None) -> list[str]:
    if values in (None, ""):
        return []
    if not isinstance(values, list):
        raise ValidationError({label: ["Doit etre une liste de creneaux."]})
    allowed = _slot_set(department_id, academic_year_id)
    cleaned = []
    for value in values:
        text = " ".join(str(value).split())
        if text not in allowed:
            raise ValidationError({label: [f"Creneau inconnu : « {text} » (ex. « Lundi 08:00-09:30 »)."]})
        cleaned.append(text)
    return cleaned


# --------------------------------------------------------------------------- campagne
def refresh_campaign(campaign: WishCampaign, *, request=None) -> WishCampaign:
    """Ferme automatiquement une campagne ouverte dont l'echeance est passee."""
    if campaign.status == CampaignStatus.OPEN and timezone.now() >= campaign.closes_at:
        campaign.status = CampaignStatus.CLOSED
        campaign.closed_at = campaign.closes_at
        campaign.save(update_fields=["status", "closed_at", "updated_at"])
        log("campaign_auto_closed", actor=None, target=campaign, request=request)
    return campaign


def open_campaign(*, actor, department, academic_year, title, opens_at, closes_at, request=None) -> WishCampaign:
    campaign = WishCampaign(
        academic_year=academic_year, department=department, title=title,
        opens_at=opens_at, closes_at=closes_at, status=CampaignStatus.OPEN, created_by=actor if actor and actor.pk else None,
    )
    ensure_campaign_admin(actor, campaign)
    if closes_at <= opens_at:
        raise ValidationError({"closes_at": ["La fermeture doit suivre l'ouverture."]})
    if closes_at <= timezone.now():
        raise ValidationError({"closes_at": ["La fermeture doit etre dans le futur."]})
    if WishCampaign.objects.filter(department=department, academic_year=academic_year).exists():
        raise ConflictError("Une campagne existe deja pour ce departement et cette annee.")
    with transaction.atomic():
        campaign.save()
        log("campaign_opened", actor=actor, target=campaign, request=request,
            after={"title": title, "opens_at": opens_at.isoformat(), "closes_at": closes_at.isoformat()})
        notify_many(
            department_teachers(department),
            title="Campagne de voeux ouverte",
            message=(
                f"La campagne « {title} » est ouverte jusqu'au {timezone.localtime(closes_at):%d/%m/%Y %H:%M}. "
                f"Deposez au moins {MIN_CHOICES} voeux classes."
            ),
            category="academique",
            target_type="wish_campaign",
            target_id=str(campaign.pk),
            dedup_key=f"wish-campaign-opened-{campaign.pk}",
        )
    return campaign


def close_campaign(*, actor, campaign, request=None) -> WishCampaign:
    ensure_campaign_admin(actor, campaign)
    if campaign.status == CampaignStatus.CLOSED:
        raise ConflictError("Cette campagne est deja fermee.")
    with transaction.atomic():
        campaign.status = CampaignStatus.CLOSED
        campaign.closed_at = timezone.now()
        campaign.closed_by = actor if actor and actor.pk else None
        campaign.save(update_fields=["status", "closed_at", "closed_by", "updated_at"])
        log("campaign_closed", actor=actor, target=campaign, request=request)
        sheets = campaign.wishes.filter(status=WishStatus.SUBMITTED).select_related("teacher")
        notify_many(
            [sheet.teacher for sheet in sheets],
            title="Campagne de voeux fermee",
            message=f"La campagne « {campaign.title} » est fermee : vos voeux ne sont plus modifiables.",
            category="academique",
            target_type="wish_campaign",
            target_id=str(campaign.pk),
            dedup_key=f"wish-campaign-closed-{campaign.pk}",
        )
    return campaign


def send_reminders(*, now: datetime | None = None) -> list[TeacherWish]:
    """RG-17 : rappel automatique 2 jours avant la fermeture."""
    now = now or timezone.now()
    horizon = now + timedelta(days=REMINDER_WINDOW_DAYS)
    reminded = []
    for campaign in WishCampaign.objects.filter(
        status=CampaignStatus.OPEN, reminder_sent_at__isnull=True, closes_at__gt=now, closes_at__lte=horizon
    ).select_related("department"):
        teachers = department_teachers(campaign.department)
        submitted = set(campaign.wishes.filter(status=WishStatus.SUBMITTED).values_list("teacher_id", flat=True))
        pending = [teacher for teacher in teachers if teacher.pk not in submitted]
        for teacher in pending:
            notify(
                recipient=teacher,
                title="Rappel : campagne de voeux",
                message=(
                    f"La campagne « {campaign.title} » ferme le "
                    f"{timezone.localtime(campaign.closes_at):%d/%m/%Y %H:%M}. Deposez vos voeux."
                ),
                category="academique",
                level="warning",
                target_type="wish_campaign",
                target_id=str(campaign.pk),
                dedup_key=f"wish-reminder-{campaign.pk}-{teacher.pk}",
            )
            reminded.append(teacher)
        campaign.reminder_sent_at = now
        campaign.save(update_fields=["reminder_sent_at", "updated_at"])
        log("campaign_reminder", actor=None, target=campaign, metadata={"teachers": len(pending)})
    return reminded


# --------------------------------------------------------------------------- voeux
def ensure_can_submit(teacher, campaign: WishCampaign) -> None:
    refresh_campaign(campaign)
    if campaign.status != CampaignStatus.OPEN:
        raise ConflictError("La campagne est fermee : vos voeux ne sont plus modifiables.")
    if not has_any_role(teacher, (TEACHER,), department=campaign.department, faculty=campaign.department.faculty):
        raise PermissionDeniedError("Cette campagne ne concerne pas vos enseignements.")
    if is_vacataire(teacher):
        raise PermissionDeniedError("Les vacataires ne deposent pas de voeux : N1 les affecte directement (RG-22).")


def teacher_sheet(teacher, campaign: WishCampaign) -> TeacherWish:
    sheet, _ = TeacherWish.objects.get_or_create(campaign=campaign, teacher=teacher)
    return sheet


def save_wishes(*, actor, campaign, choices, preferred_slots=None, unavailable_slots=None,
                submit: bool = False, request=None) -> TeacherWish:
    """Enregistre la fiche ; ``submit`` verifie les 3 voeux classes (RG-17)."""
    ensure_can_submit(actor, campaign)
    if not isinstance(choices, list) or not choices:
        raise ValidationError({"choices": ["Au moins un voeu est attendu."]})
    if submit and len(choices) < MIN_CHOICES:
        raise ValidationError({"choices": [f"Au moins {MIN_CHOICES} voeux classes sont obligatoires."]})

    preferred = validate_slots(preferred_slots, "preferred_slots", campaign.department_id, campaign.academic_year_id)
    unavailable = validate_slots(
        unavailable_slots, "unavailable_slots", campaign.department_id, campaign.academic_year_id
    )
    if set(preferred) & set(unavailable):
        raise ValidationError({"unavailable_slots": ["Un creneau ne peut etre a la fois prefere et indisponible."]})

    ranks, modules = set(), set()
    cleaned = []
    for index, item in enumerate(choices, start=1):
        module = item.get("module")
        session_type = str(item.get("session_type") or "CM").upper()
        weekly = item.get("weekly_sessions", 1)
        if session_type not in SessionType.values:
            raise ValidationError({"choices": [f"Type de seance invalide : {session_type}."]})
        try:
            weekly = int(weekly)
        except (TypeError, ValueError):
            raise ValidationError({"choices": ["Le nombre de seances doit etre un entier."]}) from None
        if weekly < 1:
            raise ValidationError({"choices": ["Le nombre de seances doit etre positif."]})
        if module is None or module.pk is None:
            raise ValidationError({"choices": ["Module inconnu."]})
        if module.teaching_unit.program.department_id != campaign.department_id:
            raise ValidationError({"choices": [f"Le module {module.code} n'appartient pas au departement."]})
        if not module.is_active:
            raise ValidationError({"choices": [f"Le module {module.code} n'est plus actif."]})
        rank = item.get("rank", index)
        try:
            rank = int(rank)
        except (TypeError, ValueError):
            raise ValidationError({"choices": ["Le rang doit etre un entier."]}) from None
        if rank in ranks:
            raise ValidationError({"choices": [f"Rang {rank} en double."]})
        if (module.pk, session_type) in modules:
            raise ValidationError({"choices": [f"Module {module.code} ({session_type}) propose deux fois."]})
        ranks.add(rank)
        modules.add((module.pk, session_type))
        cleaned.append({"module": module, "session_type": session_type,
                        "weekly_sessions": weekly, "rank": rank})

    with transaction.atomic():
        sheet = teacher_sheet(actor, campaign)
        before = {"status": sheet.status, "choices": sheet.choices.count()}
        sheet.preferred_slots = preferred
        sheet.unavailable_slots = unavailable
        sheet.status = WishStatus.SUBMITTED if submit else WishStatus.DRAFT
        sheet.submitted_at = timezone.now() if submit else sheet.submitted_at
        sheet.save()
        sheet.choices.all().delete()
        WishChoice.objects.bulk_create(
            [
                WishChoice(wish=sheet, module=item["module"], rank=item["rank"],
                           session_type=item["session_type"], weekly_sessions=item["weekly_sessions"])
                for item in cleaned
            ]
        )
        log(
            "wishes_saved", actor=actor, target=sheet, before=before, request=request,
            after={"status": sheet.status, "choices": len(cleaned)},
        )
    if submit:
        notify_managers(campaign, title="Fiche de voeux deposee",
                        message=f"{actor.nom_complet or actor.matricule} a depose {len(cleaned)} voeux.",
                        dedup=f"wish-submitted-{sheet.pk}")
    return sheet


def notify_managers(campaign, *, title: str, message: str, dedup: str) -> None:
    managers = User.objects.filter(
        pk__in=UserRole.objects.filter(
            role__code__in=tuple(ADMIN_ROLES), is_active=True
        ).filter(Q(department=campaign.department) | Q(faculty=campaign.department.faculty)).values_list("user_id", flat=True)
    ).distinct()
    notify_many(
        managers, title=title, message=message, category="academique",
        target_type="wish_campaign", target_id=str(campaign.pk), dedup_key=dedup,
    )


# --------------------------------------------------------------------------- propositions
def _need_map(campaign) -> dict:
    return {
        (need.module_id, need.session_type): need for need in campaign.needs.select_related("module")
    }


def _candidates(campaign) -> dict:
    """Voeux classes par (module, type) : {(module_id, type): [(rank, teacher)]}."""
    ranked = {}
    for choice in WishChoice.objects.filter(wish__campaign=campaign, wish__status=WishStatus.SUBMITTED).select_related(
        "wish__teacher"
    ):
        key = (choice.module_id, choice.session_type)
        ranked.setdefault(key, []).append((choice.rank, choice.wish.teacher))
    for values in ranked.values():
        values.sort(key=lambda item: item[0])
    return ranked


def generate_proposals(*, actor, campaign, request=None) -> list[ChargeProposal]:
    """Propositions : voeux prioritaires, charges equilibrees entre enseignants.

    Chaque besoin declare (module + type) recoit l'enseignant le mieux classe
    encore disponible, en penalisant la surcharge. Aucun besoin -> aucune
    proposition inventee.
    """
    ensure_campaign_admin(actor, campaign)
    refresh_campaign(campaign, request=request)
    needs = list(campaign.needs.select_related("module__teaching_unit__program__department"))
    if not needs:
        raise ValidationError({"needs": ["Declarez d'abord les besoins d'enseignement."]})
    candidates = _candidates(campaign)
    existing = list(campaign.proposals.filter(status=ProposalStatus.CONFIRMED))
    assigned: set[tuple[int, str]] = set()

    proposed: list[ChargeProposal] = []
    with transaction.atomic():
        for need in needs:
            key = (need.module_id, need.session_type)
            if any(item.module_id == key[0] and item.session_type == key[1] for item in existing):
                continue
            options = [(rank, teacher) for rank, teacher in candidates.get(key, [])
                       if _teacher_can_teach(teacher, need.module) and not is_vacataire(teacher)]
            if not options:
                continue
            reference = None
            best = None
            for rank, teacher in options:
                load = teacher_load(
                    teacher.pk, existing + proposed, campaign.department_id, campaign.academic_year_id
                )["total_hours"]
                ref, _label = weekly_reference(teacher, campaign.department_id, campaign.academic_year_id)
                weights = effective_weights(campaign.department_id, campaign.academic_year_id)
                overload = max(0.0, load + need.weekly_sessions * WORKLOAD_HOUR_FACTOR * weights[need.session_type] - ref)
                score = (overload, rank, load, teacher.pk)
                if best is None or score < best[0]:
                    best = (score, rank, teacher)
            _score, rank, teacher = best
            # Regeneration : un besoin n'a qu'une proposition active ; on remplace
            # la proposition non confirmee existante (contrainte d'unicite).
            ChargeProposal.objects.filter(
                campaign=campaign,
                module=need.module,
                session_type=need.session_type,
                status=ProposalStatus.PROPOSED,
            ).delete()
            proposal = ChargeProposal.objects.create(
                campaign=campaign, module=need.module, teacher=teacher, session_type=need.session_type,
                weekly_sessions=need.weekly_sessions, source=ProposalSource.WISH,
                status=ProposalStatus.PROPOSED, rank_used=rank,
            )
            proposed.append(proposal)
            assigned.add(key)
        campaign.proposals.filter(status=ProposalStatus.PROPOSED, source=ProposalSource.WISH).exclude(
            pk__in=[item.pk for item in proposed]
        ).delete()
        log("proposals_generated", actor=actor, target=campaign, request=request,
            after={"proposals": len(proposed), "needs": len(needs)})
    return proposed


def adjust_proposal(*, actor, proposal, teacher=None, weekly_sessions=None, request=None) -> ChargeProposal:
    ensure_campaign_admin(actor, proposal.campaign)
    if proposal.status == ProposalStatus.CONFIRMED:
        raise ConflictError("Une affectation confirmee ne peut plus etre modifiee par cette voie.")
    before_teacher = proposal.teacher_id
    if teacher is not None:
        if not _teacher_can_teach(teacher, proposal.module):
            raise ValidationError({"teacher": ["Cet enseignant n'est pas rattache au parcours du module."]})
        proposal.teacher = teacher
    if weekly_sessions is not None:
        try:
            weekly_sessions = int(weekly_sessions)
        except (TypeError, ValueError):
            raise ValidationError({"weekly_sessions": ["Doit etre un entier."]}) from None
        if weekly_sessions < 1:
            raise ValidationError({"weekly_sessions": ["Doit etre positif."]})
        proposal.weekly_sessions = weekly_sessions
    if proposal.teacher_id != before_teacher:
        proposal.source = ProposalSource.DIRECT
        proposal.rank_used = None
    proposal.save()
    log("proposal_adjusted", actor=actor, target=proposal, request=request,
        after={"teacher": proposal.teacher_id, "weekly_sessions": proposal.weekly_sessions})
    return proposal


def add_need(*, actor, campaign, module, session_type, weekly_sessions=1, request=None) -> TeachingNeed:
    ensure_campaign_admin(actor, campaign)
    ref = refresh_campaign(campaign, request=request)
    if ref.status == CampaignStatus.CLOSED and campaign.proposals.filter(status=ProposalStatus.CONFIRMED).exists():
        raise ConflictError("Les charges de cette campagne sont deja confirmees.")
    session_type = str(session_type).upper()
    if session_type not in SessionType.values:
        raise ValidationError({"session_type": ["Type de seance invalide."]})
    if module.teaching_unit.program.department_id != campaign.department_id:
        raise ValidationError({"module": ["Ce module n'appartient pas au departement."]})
    try:
        weekly_sessions = int(weekly_sessions)
    except (TypeError, ValueError):
        raise ValidationError({"weekly_sessions": ["Doit etre un entier."]}) from None
    need, created = TeachingNeed.objects.get_or_create(
        campaign=campaign, module=module, session_type=session_type,
        defaults={"weekly_sessions": max(1, weekly_sessions)},
    )
    if not created:
        need.weekly_sessions = max(1, weekly_sessions)
        need.save(update_fields=["weekly_sessions", "updated_at"])
    log("need_saved", actor=actor, target=need, request=request)
    return need


def validate_proposal(proposal: ChargeProposal) -> dict:
    """Controle avant confirmation : eligibilite et charge apres affectation."""
    if not _teacher_can_teach(proposal.teacher, proposal.module):
        raise ValidationError({"teacher": ["Cet enseignant n'est pas rattache au parcours du module."]})
    if not proposal.teacher.is_active:
        raise ValidationError({"teacher": ["Cet enseignant est inactif."]})
    campaign = proposal.campaign
    others = list(campaign.proposals.exclude(pk=proposal.pk).exclude(status=ProposalStatus.REJECTED))
    load = teacher_load(proposal.teacher_id, others + [proposal], campaign.department_id, campaign.academic_year_id)
    reference, grade = weekly_reference(proposal.teacher, campaign.department_id, campaign.academic_year_id)
    return {
        "total_hours": load["total_hours"],
        "reference_hours": reference,
        "grade": grade,
        "status": load_status(load["total_hours"], reference),
        "is_vacataire": is_vacataire(proposal.teacher),
    }


def confirm_proposals(*, actor, campaign, ids=None, request=None) -> dict:
    """Valide et confirme les propositions ; alimente M1 (TeachingAssignment)."""
    ensure_campaign_admin(actor, campaign)
    queryset = campaign.proposals.filter(status=ProposalStatus.PROPOSED).select_related(
        "module__teaching_unit__program__department", "teacher"
    )
    if ids:
        queryset = queryset.filter(pk__in=ids)
    proposals = list(queryset)
    if not proposals:
        raise ConflictError("Aucune proposition a confirmer.")
    results = []
    with transaction.atomic():
        for proposal in proposals:
            validation = validate_proposal(proposal)
            assignment, _created = TeachingAssignment.objects.get_or_create(
                teacher=proposal.teacher, module=proposal.module, academic_year=campaign.academic_year,
            )
            proposal.status = ProposalStatus.CONFIRMED
            proposal.teaching_assignment = assignment
            proposal.decided_by = actor if actor and actor.pk else None
            proposal.decided_at = timezone.now()
            proposal.save(update_fields=["status", "teaching_assignment", "decided_by", "decided_at", "updated_at"])
            log("proposal_confirmed", actor=actor, target=proposal, request=request,
                after={"teacher": proposal.teacher_id, "assignment": assignment.pk})
            notify(
                recipient=proposal.teacher,
                title="Affectation confirmee",
                message=(
                    f"Charge confirmee : {proposal.module.name} ({proposal.session_type}) x"
                    f"{proposal.weekly_sessions} seance(s)/semaine. "
                    f"Total {validation['total_hours']} h/semaine (reference {validation['reference_hours']} h)."
                ),
                category="academique",
                target_type="charge_proposal",
                target_id=str(proposal.pk),
                dedup_key=f"charge-confirmed-{proposal.pk}",
            )
            results.append({"proposal": proposal, "validation": validation})
    return {"proposals": proposals, "results": results}


def assign_direct(*, actor, campaign, module, session_type, weekly_sessions, teacher, request=None) -> ChargeProposal:
    """RG-22 : N1 affecte directement un vacataire a un besoin non couvert."""
    ensure_campaign_admin(actor, campaign)
    if not _teacher_can_teach(teacher, module):
        raise ValidationError({"teacher": ["Cet enseignant n'est pas rattache au parcours du module."]})
    key = {"campaign": campaign, "module": module, "session_type": str(session_type).upper()}
    if ChargeProposal.objects.filter(**key).exists():
        raise ConflictError("Ce besoin d'enseignement est deja couvert par une proposition.")
    proposal = ChargeProposal(
        campaign=campaign, module=module, teacher=teacher, session_type=key["session_type"],
        weekly_sessions=max(1, int(weekly_sessions)), source=ProposalSource.DIRECT, status=ProposalStatus.PROPOSED,
    )
    with transaction.atomic():
        proposal.save()
        validation = validate_proposal(proposal)
        assignment, _created = TeachingAssignment.objects.get_or_create(
            teacher=teacher, module=module, academic_year=campaign.academic_year
        )
        proposal.status = ProposalStatus.CONFIRMED
        proposal.teaching_assignment = assignment
        proposal.decided_by = actor if actor and actor.pk else None
        proposal.decided_at = timezone.now()
        proposal.save()
        log("vacataire_assigned", actor=actor, target=proposal, request=request,
            after={"teacher": teacher.pk, "assignment": assignment.pk})
        notify(
            recipient=teacher,
            title="Affectation directe",
            message=(
                f"N1 vous affecte {module.name} ({proposal.session_type}) x{proposal.weekly_sessions} seance(s)/semaine."
            ),
            category="academique",
            target_type="charge_proposal",
            target_id=str(proposal.pk),
            dedup_key=f"charge-direct-{proposal.pk}",
        )
    proposal.validation = validation
    return proposal


# --------------------------------------------------------------------------- TB-03
def dashboard(*, campaign, actor) -> dict:
    """TB-03 : voeux, couverture des charges, sous-charge et surcharge."""
    ensure_campaign_admin(actor, campaign)
    refresh_campaign(campaign)
    teachers = list(department_teachers(campaign.department))
    submitted = set(campaign.wishes.filter(status=WishStatus.SUBMITTED).values_list("teacher_id", flat=True))
    proposals = list(campaign.proposals.exclude(status=ProposalStatus.REJECTED).select_related("teacher"))
    confirmed = [item for item in proposals if item.status == ProposalStatus.CONFIRMED]
    needs = list(campaign.needs.select_related("module"))
    covered = {(item.module_id, item.session_type) for item in confirmed}
    rows = []
    for teacher in teachers:
        reference, grade = weekly_reference(teacher, campaign.department_id, campaign.academic_year_id)
        load = teacher_load(teacher.pk, proposals, campaign.department_id, campaign.academic_year_id)
        rows.append({
            "teacher_id": teacher.pk,
            "teacher": teacher.nom_complet or teacher.matricule,
            "grade": grade,
            "is_vacataire": is_vacataire(teacher),
            "wish_submitted": teacher.pk in submitted,
            "CM": load["CM"], "TD": load["TD"], "TP": load["TP"],
            "total_hours": load["total_hours"],
            "reference_hours": reference,
            "difference_hours": round(load["total_hours"] - reference, 2),
            "status": load_status(load["total_hours"], reference),
        })
    rows.sort(key=lambda item: (-item["difference_hours"], item["teacher"]))
    return {
        "campaign": {
            "id": campaign.pk, "title": campaign.title, "status": campaign.status,
            "opens_at": campaign.opens_at, "closes_at": campaign.closes_at,
        },
        "teacher_count": len(teachers),
        "submitted_count": len(submitted),
        "pending_count": max(0, len(teachers) - len(submitted)),
        "needs_count": len(needs),
        "covered_count": len(covered),
        "uncovered": [
            {"module": need.module.name, "module_id": need.module_id, "session_type": need.session_type,
             "weekly_sessions": need.weekly_sessions}
            for need in needs if (need.module_id, need.session_type) not in covered
        ],
        "overloaded": [row for row in rows if row["status"] == "OVERLOAD"],
        "underloaded": [row for row in rows if row["status"] == "UNDERLOAD"],
        "results": rows,
    }

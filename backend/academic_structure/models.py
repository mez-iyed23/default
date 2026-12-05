"""Modèles de la structure académique.

Hiérarchie retenue (adaptée à une université tunisienne) :

    Faculté -> Département -> Parcours (programme)
    Parcours + Année académique -> Semestre -> Unité d'enseignement -> Module

Les personnes sont rattachées via :

* ``StudentEnrollment`` : inscription d'un étudiant à un parcours pour une année ;
* ``TeachingAssignment`` : affectation d'un enseignant à un module pour une année.
"""

from __future__ import annotations

from django.conf import settings
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import models, transaction
from django.db.models import F, Q
from django.utils import timezone

from core.models import TimeStampedModel

__all__ = [
    "AcademicYear",
    "DebtEnrollment",
    "Department",
    "Faculty",
    "Module",
    "Program",
    "Semester",
    "StudentEnrollment",
    "TeachingAssignment",
    "TeachingUnit",
]


class Faculty(TimeStampedModel):
    """Faculté ou institut."""

    code = models.CharField("code", max_length=20, unique=True)
    name = models.CharField("nom", max_length=150)
    is_active = models.BooleanField("actif", default=True)

    class Meta:
        verbose_name = "faculté"
        verbose_name_plural = "facultés"
        ordering = ["code"]

    def __str__(self) -> str:
        return f"{self.code} — {self.name}"


class Department(TimeStampedModel):
    """Département rattaché à une faculté."""

    faculty = models.ForeignKey(
        Faculty, on_delete=models.CASCADE, related_name="departments", verbose_name="faculté"
    )
    code = models.CharField("code", max_length=20)
    name = models.CharField("nom", max_length=150)
    is_active = models.BooleanField("actif", default=True)

    class Meta:
        verbose_name = "département"
        verbose_name_plural = "départements"
        ordering = ["faculty__code", "code"]
        constraints = [
            models.UniqueConstraint(
                fields=["faculty", "code"], name="uniq_department_code_per_faculty"
            )
        ]

    def __str__(self) -> str:
        return f"{self.faculty.code}/{self.code} — {self.name}"


class Program(TimeStampedModel):
    """Parcours / filière (licence, master, ingénieur, doctorat)."""

    class Degree(models.TextChoices):
        LICENCE = "licence", "Licence"
        MASTER = "master", "Master"
        INGENIEUR = "ingenieur", "Ingénieur"
        DOCTORAT = "doctorat", "Doctorat"

    department = models.ForeignKey(
        Department,
        on_delete=models.CASCADE,
        related_name="programs",
        verbose_name="département",
    )
    code = models.CharField("code", max_length=20)
    name = models.CharField("nom", max_length=150)
    degree = models.CharField(
        "diplôme", max_length=16, choices=Degree.choices, default=Degree.LICENCE
    )
    duration_years = models.PositiveSmallIntegerField("durée (années)", default=3)
    is_active = models.BooleanField("actif", default=True)

    class Meta:
        verbose_name = "parcours"
        verbose_name_plural = "parcours"
        ordering = ["department__code", "code"]
        constraints = [
            models.UniqueConstraint(
                fields=["department", "code"], name="uniq_program_code_per_department"
            )
        ]

    def __str__(self) -> str:
        return f"{self.code} — {self.name}"


class AcademicYear(TimeStampedModel):
    """Année universitaire, par exemple ``2025-2026``."""

    label = models.CharField("libellé", max_length=20, unique=True)
    start_date = models.DateField("début")
    end_date = models.DateField("fin")
    is_current = models.BooleanField(
        "année en cours", default=False, help_text="Une seule année peut être courante."
    )

    class Meta:
        verbose_name = "année académique"
        verbose_name_plural = "années académiques"
        ordering = ["-start_date"]
        constraints = [
            models.CheckConstraint(
                condition=Q(end_date__gt=F("start_date")),
                name="academic_year_end_after_start",
            )
        ]

    def clean(self):
        if self.start_date and self.end_date and self.end_date <= self.start_date:
            raise DjangoValidationError(
                {"end_date": "La date de fin doit être postérieure à la date de début."}
            )

    def save(self, *args, **kwargs):
        with transaction.atomic():
            super().save(*args, **kwargs)
            if self.is_current:
                # Une seule année courante : on retire le drapeau des autres.
                AcademicYear.objects.exclude(pk=self.pk).filter(
                    is_current=True
                ).update(is_current=False)

    def __str__(self) -> str:
        return self.label


class Semester(TimeStampedModel):
    """Semestre d'un parcours pour une année académique donnée."""

    program = models.ForeignKey(
        Program, on_delete=models.CASCADE, related_name="semesters", verbose_name="parcours"
    )
    academic_year = models.ForeignKey(
        AcademicYear,
        on_delete=models.CASCADE,
        related_name="semesters",
        verbose_name="année académique",
    )
    number = models.PositiveSmallIntegerField("numéro")
    label = models.CharField("libellé", max_length=50, blank=True)
    start_date = models.DateField("début", null=True, blank=True)
    end_date = models.DateField("fin", null=True, blank=True)

    class Meta:
        verbose_name = "semestre"
        verbose_name_plural = "semestres"
        ordering = ["academic_year__start_date", "program__code", "number"]
        constraints = [
            models.UniqueConstraint(
                fields=["program", "academic_year", "number"],
                name="uniq_semester_number_per_program_year",
            ),
            models.CheckConstraint(
                condition=Q(number__gte=1) & Q(number__lte=12),
                name="semester_number_between_1_and_12",
            ),
        ]

    def __str__(self) -> str:
        return self.label or f"{self.program.code} S{self.number} ({self.academic_year.label})"


class TeachingUnit(TimeStampedModel):
    """Unité d'enseignement (UE) regroupant plusieurs modules."""

    program = models.ForeignKey(
        Program,
        on_delete=models.CASCADE,
        related_name="teaching_units",
        verbose_name="parcours",
    )
    semester = models.ForeignKey(
        Semester,
        on_delete=models.CASCADE,
        related_name="teaching_units",
        verbose_name="semestre",
    )
    code = models.CharField("code", max_length=20)
    name = models.CharField("nom", max_length=150)
    credits = models.PositiveSmallIntegerField("crédits", default=0)

    class Meta:
        verbose_name = "unité d'enseignement"
        verbose_name_plural = "unités d'enseignement"
        ordering = ["program__code", "code"]
        constraints = [
            models.UniqueConstraint(
                fields=["program", "code"], name="uniq_teaching_unit_code_per_program"
            )
        ]

    def clean(self):
        if self.semester_id and self.program_id:
            if self.semester.program_id != self.program_id:
                raise DjangoValidationError(
                    {"semester": "Le semestre doit appartenir au même parcours."}
                )

    def __str__(self) -> str:
        return f"{self.code} — {self.name}"


class Module(TimeStampedModel):
    """Module d'enseignement.

    Le nom d'un module n'est **pas** unique : deux parcours peuvent avoir un
    module « Algorithmique ». L'identité réelle est le couple
    ``(unité d'enseignement, code)``.
    """

    class Kind(models.TextChoices):
        OBLIGATOIRE = "obligatoire", "Obligatoire"
        OPTIONNEL = "optionnel", "Optionnel"
        TRANSVERSAL = "transversal", "Transversal"

    teaching_unit = models.ForeignKey(
        TeachingUnit,
        on_delete=models.CASCADE,
        related_name="modules",
        verbose_name="unité d'enseignement",
    )
    code = models.CharField("code", max_length=20)
    name = models.CharField("nom", max_length=150)
    credits = models.PositiveSmallIntegerField("crédits", default=0)
    coefficient = models.PositiveSmallIntegerField("coefficient", default=1)
    kind = models.CharField(
        "type", max_length=16, choices=Kind.choices, default=Kind.OBLIGATOIRE
    )
    is_active = models.BooleanField("actif", default=True)

    class Meta:
        verbose_name = "module"
        verbose_name_plural = "modules"
        ordering = ["teaching_unit__program__code", "code"]
        constraints = [
            models.UniqueConstraint(
                fields=["teaching_unit", "code"],
                name="uniq_module_code_per_teaching_unit",
            )
        ]
        indexes = [
            models.Index(fields=["name"]),
            models.Index(fields=["teaching_unit", "is_active"]),
        ]

    @property
    def program(self):
        """Parcours du module (raccourci de lecture)."""
        return self.teaching_unit.program

    @property
    def full_code(self) -> str:
        """Code qualifié, unique dans l'établissement."""
        return (
            f"{self.teaching_unit.program.code}-"
            f"{self.teaching_unit.code}-{self.code}"
        )

    def __str__(self) -> str:
        return f"{self.full_code} — {self.name}"


class StudentEnrollment(TimeStampedModel):
    """Inscription d'un étudiant à un parcours pour une année académique."""

    class Status(models.TextChoices):
        ACTIVE = "actif", "Actif"
        SUSPENDED = "suspendu", "Suspendu"
        COMPLETED = "diplome", "Diplômé"
        WITHDRAWN = "abandon", "Abandon"

    student = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="enrollments",
        verbose_name="étudiant",
    )
    program = models.ForeignKey(
        Program, on_delete=models.CASCADE, related_name="enrollments", verbose_name="parcours"
    )
    academic_year = models.ForeignKey(
        AcademicYear,
        on_delete=models.CASCADE,
        related_name="enrollments",
        verbose_name="année académique",
    )
    level = models.PositiveSmallIntegerField("niveau", default=1)
    status = models.CharField(
        "statut", max_length=16, choices=Status.choices, default=Status.ACTIVE
    )

    class Meta:
        verbose_name = "inscription étudiant"
        verbose_name_plural = "inscriptions étudiants"
        ordering = ["-academic_year__start_date", "program__code", "student__last_name"]
        constraints = [
            models.UniqueConstraint(
                fields=["student", "program", "academic_year"],
                name="uniq_enrollment_per_student_program_year",
            )
        ]

    def __str__(self) -> str:
        return f"{self.student.matricule} — {self.program.code} ({self.academic_year.label})"


class DebtEnrollment(TimeStampedModel):
    """CDC M2 / RG-21 : etudiant en dette inscrit a un module.

    L'etudiant conserve son groupe d'origine (parcours + niveau figes ici) et
    suit le module en dette : il figure au roster de ce module sans changer de
    cohorte. L'unicite empeche une double inscription au meme module.
    """

    student = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="debt_enrollments",
        verbose_name="étudiant",
    )
    module = models.ForeignKey(
        Module, on_delete=models.CASCADE, related_name="debt_enrollments", verbose_name="module en dette"
    )
    academic_year = models.ForeignKey(
        AcademicYear,
        on_delete=models.CASCADE,
        related_name="debt_enrollments",
        verbose_name="année académique",
    )
    original_program = models.ForeignKey(
        Program, on_delete=models.PROTECT, related_name="debt_origin", verbose_name="parcours d'origine"
    )
    original_level = models.PositiveSmallIntegerField("niveau d'origine", default=1)
    #: RG-21 : sous-groupe TD/TP de la cohorte d'origine de l'etudiant (celui
    #: dans lequel il suit normalement ses seances, hors la dette). Vide =
    #: inconnu ou toute la promotion : le chevauchement se detecte alors sans
    #: filtrer par groupe (comportement degrade, pas une erreur).
    original_group_label = models.CharField(
        "groupe d'origine", max_length=20, blank=True, default=""
    )
    #: RG-21 : « groupe de la dette » (entite CDC) : le sous-groupe TD/TP que
    #: l'etudiant suit pour ce module. Vide = toute la promotion (CM
    #: uniquement, ou dette sans TD/TP) : aucune ambiguite de groupe.
    group_label = models.CharField("groupe de la dette", max_length=20, blank=True, default="")
    notes = models.CharField("remarques", max_length=255, blank=True, default="")
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
        verbose_name="créé par",
    )

    class Meta:
        verbose_name = "inscription en dette"
        verbose_name_plural = "inscriptions en dette"
        ordering = ["academic_year__label", "module__code", "student__last_name"]
        constraints = [
            models.UniqueConstraint(
                fields=["student", "module", "academic_year"],
                name="uniq_debt_per_student_module_year",
            )
        ]

    def __str__(self) -> str:
        return f"{self.student.matricule} — dette {self.module.code} ({self.academic_year.label})"


class TeachingAssignment(TimeStampedModel):
    """Affectation d'un enseignant à un module pour une année académique."""

    class Responsibility(models.TextChoices):
        RESPONSABLE = "responsable", "Responsable de module"
        ENSEIGNANT = "enseignant", "Enseignant"

    teacher = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="teaching_assignments",
        verbose_name="enseignant",
    )
    module = models.ForeignKey(
        Module, on_delete=models.CASCADE, related_name="teaching_assignments", verbose_name="module"
    )
    academic_year = models.ForeignKey(
        AcademicYear,
        on_delete=models.CASCADE,
        related_name="teaching_assignments",
        verbose_name="année académique",
    )
    responsibility = models.CharField(
        "responsabilité",
        max_length=16,
        choices=Responsibility.choices,
        default=Responsibility.ENSEIGNANT,
    )

    class Meta:
        verbose_name = "affectation d'enseignement"
        verbose_name_plural = "affectations d'enseignement"
        ordering = ["-academic_year__start_date", "module__code"]
        constraints = [
            models.UniqueConstraint(
                fields=["teacher", "module", "academic_year"],
                name="uniq_teaching_assignment_per_teacher_module_year",
            )
        ]

    def __str__(self) -> str:
        return f"{self.teacher.matricule} → {self.module.full_code} ({self.academic_year.label})"


def current_academic_year():
    """Retourne l'année académique marquée comme courante, sinon la plus récente."""
    today = timezone.localdate()
    return (
        AcademicYear.objects.filter(is_current=True).first()
        or AcademicYear.objects.filter(start_date__lte=today, end_date__gte=today).first()
        or AcademicYear.objects.order_by("-start_date").first()
    )

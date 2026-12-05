"""Modèle utilisateur du projet.

Un utilisateur peut cumuler plusieurs rôles (A1, A2, A3, N1, N2, N3) : le rôle
n'est donc **pas** stocké ici mais dans l'application ``authorization``. Ce
modèle ne porte que l'identité stable de la personne.

Deux identifiants coexistent :

* ``matricule`` : identifiant métier utilisé pour se connecter (unique) ;
* ``progres_id`` : identifiant externe provenant de PROGRES (unique, nullable),
  qui sert de clé d'idempotence pour la synchronisation. On ne s'appuie jamais
  sur le nom ou le prénom pour reconnaître une personne.
"""

from __future__ import annotations

from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.db import models
from django.utils import timezone

from core.models import TimeStampedModel

__all__ = ["User", "UserManager"]


class UserManager(BaseUserManager):
    """Gestionnaire d'utilisateurs basé sur le matricule."""

    use_in_migrations = True

    def _create_user(self, matricule, password=None, **extra):
        if not matricule:
            raise ValueError("Le matricule est obligatoire.")
        email = extra.pop("email", None)
        if email == "":
            email = None
        user = self.model(
            matricule=self.model.normalize_matricule(matricule),
            email=email,
            **extra,
        )
        # ``set_password`` applique le hachage : on ne stocke jamais un mot de
        # passe en clair.
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_user(self, matricule, password=None, **extra):
        """Crée un utilisateur standard."""
        extra.setdefault("is_staff", False)
        extra.setdefault("is_superuser", False)
        return self._create_user(matricule, password, **extra)

    def create_superuser(self, matricule, password=None, **extra):
        """Crée un superutilisateur (accès total, y compris l'admin Django)."""
        extra.setdefault("is_staff", True)
        extra.setdefault("is_superuser", True)
        extra.setdefault("is_active", True)
        if extra.get("is_staff") is not True:
            raise ValueError("Un superutilisateur doit avoir is_staff=True.")
        if extra.get("is_superuser") is not True:
            raise ValueError("Un superutilisateur doit avoir is_superuser=True.")
        return self._create_user(matricule, password, **extra)

    def get_by_natural_key(self, username):
        """Recherche insensible à la casse sur le matricule."""
        return self.get(matricule__iexact=self.model.normalize_matricule(username))


class User(AbstractBaseUser, PermissionsMixin, TimeStampedModel):
    """Personne connue du système (étudiant, enseignant, personnel, admin)."""

    class Source(models.TextChoices):
        PROGRES = "progres", "PROGRES"
        ADMIN = "admin", "Administration"
        LOCAL = "local", "Création locale"

    matricule = models.CharField(
        "matricule",
        max_length=32,
        unique=True,
        db_index=True,
        help_text="Identifiant de connexion, unique et stable.",
    )
    progres_id = models.CharField(
        "identifiant PROGRES",
        max_length=64,
        unique=True,
        null=True,
        blank=True,
        help_text="Clé externe stable utilisée pour la synchronisation.",
    )
    email = models.EmailField(
        "adresse e-mail", blank=True, null=True, unique=True
    )
    first_name = models.CharField("prénom", max_length=150)
    last_name = models.CharField("nom", max_length=150)

    source = models.CharField(
        "origine",
        max_length=16,
        choices=Source.choices,
        default=Source.LOCAL,
        help_text="Comment le compte a été créé (provisioning PROGRES ou non).",
    )

    is_active = models.BooleanField(
        "actif",
        default=True,
        help_text="Un compte inactif ne peut plus s'authentifier.",
    )
    is_staff = models.BooleanField(
        "accès admin",
        default=False,
        help_text="Autorise l'accès à l'interface d'administration Django.",
    )

    last_synced_at = models.DateTimeField(
        "dernière synchronisation", null=True, blank=True
    )

    objects = UserManager()

    USERNAME_FIELD = "matricule"
    REQUIRED_FIELDS = ["first_name", "last_name"]
    EMAIL_FIELD = "email"

    class Meta:
        verbose_name = "utilisateur"
        verbose_name_plural = "utilisateurs"
        ordering = ["last_name", "first_name", "matricule"]
        indexes = [
            models.Index(fields=["last_name", "first_name"]),
        ]

    # -- Normalisation ------------------------------------------------------
    @staticmethod
    def normalize_matricule(value: str) -> str:
        """Normalise un matricule : sans espaces, en majuscules."""
        if value is None:
            return ""
        return str(value).strip().replace(" ", "").upper()

    def save(self, *args, **kwargs):
        self.matricule = self.normalize_matricule(self.matricule)
        if isinstance(self.email, str):
            self.email = self.email.strip().lower() or None
        super().save(*args, **kwargs)

    # -- Affichage ----------------------------------------------------------
    @property
    def username(self) -> str:
        """Alias de compatibilite : les modules M1/M2/M3 affichent ``username``.

        L'identifiant de connexion reste le matricule (``USERNAME_FIELD``).
        """
        return self.matricule

    def get_full_name(self) -> str:
        return f"{self.first_name} {self.last_name}".strip()

    def get_short_name(self) -> str:
        return self.first_name or self.matricule

    @property
    def nom_complet(self) -> str:
        """Nom affichable (jamais utilisé comme identifiant)."""
        return self.get_full_name() or self.matricule

    def __str__(self) -> str:
        return f"{self.nom_complet} ({self.matricule})"

    # -- Rôles --------------------------------------------------------------
    def active_role_grants(self):
        """Retourne les attributions de rôle actives (import différé)."""
        from authorization.services import active_grants

        return active_grants(self)

    @property
    def role_codes(self) -> set[str]:
        """Codes des rôles actifs (``{"A1", ...}``)."""
        from authorization.services import role_codes_for

        return role_codes_for(self)

    def has_any_role(self, *codes: str) -> bool:
        """Vrai si l'utilisateur détient au moins un des rôles demandés."""
        from authorization.services import has_any_role

        return has_any_role(self, codes)

    def mark_synced(self, when=None) -> None:
        """Enregistre la date de dernière synchronisation externe."""
        self.last_synced_at = when or timezone.now()
        self.save(update_fields=["last_synced_at", "updated_at"])

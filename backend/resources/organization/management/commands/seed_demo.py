"""Jeu de données de démonstration pour les règles d'accès (R-03).

Usage : python manage.py seed_demo
"""

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand
from django.db import transaction

from access_control.models import Enrollment, ModuleGroup, Role, UserRole
from forum.models import ForumMessage, ForumThread
from organization.models import Module, Niveau, Specialite

MOT_DE_PASSE = "demo12345"

COMPTES = (
    ("enseignant.demo", "A2", "Amine", "Enseignant"),
    ("etudiant.inscrit", "A1", "Lina", "Étudiante inscrite"),
    ("etudiant.non_inscrit", "A1", "Sami", "Étudiant non inscrit"),
)


class Command(BaseCommand):
    help = (
        "Crée une spécialité, un niveau, un module, un groupe, un enseignant (A2), "
        "un étudiant inscrit et un étudiant non inscrit (A1) pour démontrer R-03."
    )

    @transaction.atomic
    def handle(self, *args, **options):
        specialite, _ = Specialite.objects.get_or_create(
            code="GL",
            defaults={"nom": "Génie logiciel", "description": "Démonstration P4 — M3"},
        )
        niveau, _ = Niveau.objects.get_or_create(
            specialite=specialite,
            code="L3",
            defaults={"nom": "Licence 3 — Génie logiciel"},
        )
        module, _ = Module.objects.get_or_create(
            niveau=niveau,
            code="GL301",
            defaults={"nom": "Architecture logicielle et ressources numériques"},
        )
        groupe, _ = ModuleGroup.objects.get_or_create(module=module, nom="Groupe 1")

        utilisateurs = {}
        for identifiant, code_role, prenom, description in COMPTES:
            utilisateur, cree = User.objects.get_or_create(
                username=identifiant,
                defaults={"first_name": prenom, "email": f"{identifiant}@example.com"},
            )
            if cree or not utilisateur.has_usable_password():
                utilisateur.set_password(MOT_DE_PASSE)
                utilisateur.save(update_fields=["password"])
            UserRole.objects.get_or_create(user=utilisateur, role=code_role)
            utilisateurs[identifiant] = utilisateur

        enrollment, _ = Enrollment.objects.get_or_create(
            etudiant=utilisateurs["etudiant.inscrit"], groupe=groupe
        )
        # Sécurité : le second étudiant ne doit aucunement être inscrit.
        Enrollment.objects.filter(
            etudiant=utilisateurs["etudiant.non_inscrit"], groupe=groupe
        ).delete()

        # R-06 : un fil de questions/réponses d'exemple sur le module.
        fil, _ = ForumThread.objects.get_or_create(
            module=module,
            titre="Comment fonctionne le contrôle d'accès aux ressources ?",
            defaults={
                "auteur": utilisateurs["etudiant.inscrit"],
                "contenu": (
                    "Bonjour, où puis-je trouver les modalités d'accès aux supports "
                    "du module ? Merci d'avance."
                ),
            },
        )
        ForumMessage.objects.get_or_create(
            thread=fil,
            auteur=utilisateurs["enseignant.demo"],
            contenu=(
                "Bonjour, les supports se consultent depuis l'espace du module ; "
                "il faut être inscrit à l'un de ses groupes pour y accéder."
            ),
            defaults={"est_reponse_enseignant": True},
        )

        self.stdout.write(self.style.SUCCESS("Jeu de démonstration R-03 / R-06 prêt."))
        self.stdout.write(f"  Spécialité        : {specialite}")
        self.stdout.write(f"  Niveau            : {niveau}")
        self.stdout.write(f"  Module            : {module} (id={module.pk})")
        self.stdout.write(
            f"  Groupe            : {groupe} — étudiant inscrit : {enrollment.etudiant.username}"
        )
        self.stdout.write("")
        self.stdout.write(f"  Comptes (mot de passe « {MOT_DE_PASSE} ») :")
        for identifiant, code_role, prenom, description in COMPTES:
            self.stdout.write(
                f"    {identifiant:<22} rôle {code_role} — {description}"
            )
        self.stdout.write("")
        self.stdout.write("  Vérification rapide :")
        self.stdout.write(
            f"    GET /api/resources/?module={module.pk}"
            "  -> 200 pour etudiant.inscrit, 403 pour etudiant.non_inscrit"
        )
        self.stdout.write(
            "    GET /api/resources/<id>/versions/1/download/"
            "  -> 200 pour l'étudiant inscrit et l'enseignant, 403 pour l'étudiant non inscrit"
        )
        self.stdout.write(
            "    POST /api/resources/upload/ (multipart : titre, module, categorie, fichier)"
            "  -> 201 pour l'enseignant, 403 pour les étudiants"
        )
        self.stdout.write(
            f"    GET /api/resources/<id>/stats/"
            "  -> 200 pour l'enseignant, 403 pour les étudiants"
        )
        self.stdout.write(
            f"    GET /api/modules/{module.pk}/forum/"
            "  -> 200 pour les inscrits et l'enseignant, 403 pour etudiant.non_inscrit"
        )
        self.stdout.write(f"    Fil de démonstration : « {fil.titre} » (id={fil.pk})")

        if Role.ETUDIANT not in {code for _, code, _, _ in COMPTES}:
            self.stdout.write(self.style.WARNING("Aucun rôle étudiant créé."))

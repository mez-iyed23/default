"""Jeu de données de démonstration du module M1 — emploi du temps.

Usage : python manage.py seed_timetable

Reproduit le jeu attendu par le CDC : 2 départements (2 spécialités), 3 groupes
par module, 90 étudiants, 8 enseignants, 6 modules, 10 salles dont une en
maintenance, un semestre et un emploi du temps sans conflit prêt à valider.
"""

from datetime import date, timedelta

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand
from django.db import transaction

from access_control.models import Enrollment, ModuleGroup, Role, UserRole
from organization.models import Module, Niveau, Specialite
from timetable.models import Creneau, Salle, Seance, Semestre, StatutSalle, StatutSeance, TypeSeance

MOT_DE_PASSE = "demo12345"

CRENEAUX = (
    (1, "08:30", "10:00"),
    (2, "10:15", "11:45"),
    (3, "13:30", "15:00"),
    (4, "15:15", "16:45"),
    (5, "17:00", "18:30"),
)

SALLES = (
    ("AMPHI-A", "Bâtiment central", 220, "Projecteur, sonorisation"),
    ("AMPHI-B", "Bâtiment central", 180, "Projecteur"),
    ("S-101", "Bâtiment A", 40, "Tableau"),
    ("S-102", "Bâtiment A", 40, "Tableau"),
    ("S-204", "Bâtiment B", 35, "Projecteur"),
    ("S-205", "Bâtiment B", 35, "Tableau"),
    ("LABO-1", "Bâtiment C", 30, "30 postes"),
    ("LABO-2", "Bâtiment C", 30, "30 postes"),
    ("LABO-3", "Bâtiment C", 24, "24 postes"),
    ("S-303", "Bâtiment B", 30, "Tableau — maintenance programmée"),
)

DEPARTEMENTS = (
    ("GL", "Génie logiciel", "L3", ("GL301", "Architecture logicielle", "GL302", "Bases de données", "GL303", "Réseaux")),
    ("SI", "Systèmes d'information", "L3", ("SI301", "Systèmes d'exploitation", "SI302", "Développement web", "SI303", "Sécurité informatique")),
)

ENSEIGNANTS = (
    ("enseignant.cherif", "Amine", "Cherif"),
    ("enseignant.meziane", "Sofia", "Meziane"),
    ("enseignant.belkacem", "Karim", "Belkacem"),
    ("enseignant.haddad", "Nadia", "Haddad"),
    ("enseignant.toumi", "Yacine", "Toumi"),
    ("enseignant.saadi", "Leila", "Saadi"),
    ("enseignant.bouzid", "Omar", "Bouzid"),
    ("enseignant.kaci", "Samira", "Kaci"),
)

PROFILS = (
    ("n1.departement", "Amina", "N1", "Département GL"),
    ("n2.faculte", "Rachid", "N2", "Faculté des sciences"),
    ("n3.rectorat", "Farid", "N3", "Rectorat"),
    ("a3.logistique", "Houda", "A3", "Support logistique"),
)

ETUDIANTS_PAR_GROUPE = 30


class Command(BaseCommand):
    help = "Crée le jeu de démonstration de l'emploi du temps (modules, salles, groupes, séances)."

    def _compte(self, identifiant, prenom, nom, role=None):
        utilisateur, cree = User.objects.get_or_create(
            username=identifiant,
            defaults={"first_name": prenom, "last_name": nom, "email": f"{identifiant}@example.com"},
        )
        if cree or not utilisateur.has_usable_password():
            utilisateur.set_password(MOT_DE_PASSE)
            utilisateur.save(update_fields=["password"])
        if role:
            UserRole.objects.get_or_create(user=utilisateur, role=role)
        return utilisateur

    @transaction.atomic
    def handle(self, *args, **options):
        aujourd_hui = date.today()
        debut_annee = aujourd_hui.year if aujourd_hui.month >= 9 else aujourd_hui.year - 1
        annee = f"{debut_annee}/{debut_annee + 1}"

        semestre, _ = Semestre.objects.get_or_create(
            code="S1",
            annee_universitaire=annee,
            defaults={
                "libelle": f"Semestre 1 — {annee}",
                "date_debut": date(debut_annee, 9, 1),
                "date_fin": date(debut_annee + 1, 1, 31),
            },
        )

        creneaux = []
        for ordre, debut, fin in CRENEAUX:
            creneau, _ = Creneau.objects.get_or_create(
                ordre=ordre,
                defaults={"heure_debut": debut, "heure_fin": fin},
            )
            creneaux.append(creneau)

        salles = []
        for index, (code, batiment, capacite, equipement) in enumerate(SALLES):
            salle, _ = Salle.objects.get_or_create(
                code=code,
                defaults={
                    "batiment": batiment,
                    "capacite": capacite,
                    "equipement": equipement,
                    "statut": StatutSalle.MAINTENANCE if index == len(SALLES) - 1 else StatutSalle.DISPONIBLE,
                },
            )
            salles.append(salle)
        disponibles = [salle for salle in salles if salle.statut == StatutSalle.DISPONIBLE]

        # Comptes transverses
        for identifiant, prenom, role, _description in PROFILS:
            self._compte(identifiant, prenom, "", role)

        enseignants = []
        for identifiant, prenom, nom in ENSEIGNANTS:
            enseignants.append(self._compte(identifiant, prenom, nom, Role.ENSEIGNANT))

        n1 = User.objects.get(username="n1.departement")

        # Taxonomie + groupes + étudiants
        modules = []
        for code_specialite, nom_specialite, code_niveau, definition in DEPARTEMENTS:
            specialite, _ = Specialite.objects.get_or_create(
                code=code_specialite, defaults={"nom": nom_specialite}
            )
            niveau, _ = Niveau.objects.get_or_create(
                specialite=specialite,
                code=code_niveau,
                defaults={"nom": f"Licence 3 — {nom_specialite}"},
            )
            for index_module in range(0, len(definition), 2):
                module, _ = Module.objects.get_or_create(
                    niveau=niveau,
                    code=definition[index_module],
                    defaults={"nom": definition[index_module + 1]},
                )
                modules.append(module)

        groupes = {}
        for module in modules:
            for numero in (1, 2, 3):
                groupe, _ = ModuleGroup.objects.get_or_create(
                    module=module, nom=f"Groupe {numero}"
                )
                groupes[(module.pk, numero)] = groupe

        etudiants = []
        for numero_groupe in (1, 2, 3):
            for index in range(1, ETUDIANTS_PAR_GROUPE + 1):
                identifiant = f"etudiant.g{numero_groupe}.{index:02d}"
                etudiant = self._compte(identifiant, f"Étudiant {numero_groupe}.{index}", "")
                UserRole.objects.get_or_create(user=etudiant, role=Role.ETUDIANT)
                etudiants.append((numero_groupe, etudiant))

        inscriptions = []
        for numero_groupe, etudiant in etudiants:
            for module in modules:
                groupe = groupes[(module.pk, numero_groupe)]
                inscriptions.append(Enrollment(etudiant=etudiant, groupe=groupe))
        Enrollment.objects.bulk_create(inscriptions, ignore_conflicts=True)

        # Séances : un CM par module et un TD par groupe, sans aucun conflit.
        seances_creees = 0
        for index_module, module in enumerate(modules):
            enseignant = enseignants[index_module]
            combos = [index_module]
            combos += [6 + index_module, 12 + index_module, 18 + index_module]
            for position, combo in enumerate(combos):
                jour = combo // len(creneaux)
                creneau = creneaux[combo % len(creneaux)]
                if jour > 5 or creneau is None:
                    continue
                groupe = None if position == 0 else groupes[(module.pk, position)]
                type_seance = TypeSeance.CM if position == 0 else TypeSeance.TD
                salle = disponibles[(combo + index_module) % len(disponibles)]
                seance, cree = Seance.objects.get_or_create(
                    semestre=semestre,
                    module=module,
                    type=type_seance,
                    groupe=groupe,
                    enseignant=enseignant,
                    salle=salle,
                    jour=jour,
                    creneau=creneau,
                    date_ponctuelle=None,
                    defaults={"statut": StatutSeance.BROUILLON, "created_by": n1},
                )
                if cree:
                    seances_creees += 1

        self.stdout.write(self.style.SUCCESS("Jeu de démonstration M1 — emploi du temps prêt."))
        self.stdout.write(f"  Semestre        : {semestre} ({semestre.date_debut} → {semestre.date_fin})")
        self.stdout.write(f"  Modules         : {len(modules)}")
        self.stdout.write(f"  Groupes         : {len(groupes)}")
        self.stdout.write(f"  Étudiants       : {len(etudiants)} ({ETUDIANTS_PAR_GROUPE} par groupe)")
        self.stdout.write(f"  Enseignants     : {len(enseignants)}")
        self.stdout.write(f"  Salles          : {len(salles)} (dont 1 en maintenance : {SALLES[-1][0]})")
        self.stdout.write(f"  Séances créées  : {seances_creees}")
        self.stdout.write("")
        self.stdout.write(f"  Comptes — mot de passe « {MOT_DE_PASSE} » :")
        self.stdout.write("    n1.departement   (N1) crée, valide et publie l'emploi du temps")
        self.stdout.write("    n2.faculte       (N2) supervise")
        self.stdout.write("    n3.rectorat      (N3) consultation")
        self.stdout.write("    a3.logistique    (A3) lecture seule")
        self.stdout.write("    enseignant.cherif(A2) consulte ses séances, dépose une demande")
        self.stdout.write("    etudiant.g1.01   (A1) consulte les séances de son groupe")
        self.stdout.write("")
        self.stdout.write("  Parcours de démonstration :")
        self.stdout.write("    1. POST /api/v1/auth/login/ {username, password} → jeton")
        self.stdout.write("    2. POST /api/v1/seances/ en doublon → 409 (conflit)")
        self.stdout.write("    3. POST /api/v1/seances/ avec la salle S-303 → 409 (maintenance R13)")
        self.stdout.write("    4. POST /api/v1/emploi-du-temps/valider/ puis .../publier/ (N1)")
        self.stdout.write("    5. GET /api/v1/seances/?semaine=AAAA-MM-JJ (vue semaine)")
        self.stdout.write("    6. POST /api/v1/demandes/ (A2) puis .../decision/ (N1) → rattrapage")
        for module in modules[:2]:
            self.stdout.write(f"    Module {module.code} — id={module.pk}")
        self.stdout.write(f"    Semestre id={semestre.pk}")

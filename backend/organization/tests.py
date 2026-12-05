import atexit
import shutil
import tempfile
from io import StringIO

from django.apps import apps
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APITestCase

from access_control.models import Enrollment, ModuleGroup
from uploads.models import Resource

from .models import ResourceCategory

MEDIA_TEST = tempfile.mkdtemp(prefix="p4-m3-seed-")
atexit.register(shutil.rmtree, MEDIA_TEST, ignore_errors=True)


class ResourceCategorySeedTests(TestCase):
    def test_les_cinq_categories_sont_creees(self):
        codes = list(ResourceCategory.objects.order_by("code").values_list("code", flat=True))
        self.assertEqual(codes, ["ANNALES", "BIBLIOGRAPHIES", "COURS", "TD", "TP"])

    def test_libelles_des_categories(self):
        libelles = {categorie.code: categorie.nom for categorie in ResourceCategory.objects.all()}
        self.assertEqual(
            libelles,
            {
                "COURS": "Cours",
                "TD": "TD",
                "TP": "TP",
                "ANNALES": "Annales",
                "BIBLIOGRAPHIES": "Bibliographies",
            },
        )


@override_settings(MEDIA_ROOT=MEDIA_TEST)
class SeedDemoTests(APITestCase):
    """Le jeu de demonstration unifie couvre les roles, M1, M2 et M3."""

    TITRE_PROGRAMME = "Corrigé TD 1 (programmé)"

    def test_seed_demo_cree_les_comptes_de_tous_les_roles(self):
        call_command("seed_demo", stdout=StringIO())
        User = apps.get_model("authentication", "User")
        attendus = {
            "ETU-2026-014": "A1",
            "ENS-0042": "A2",
            "A3-LOGISTIQUE": "A3",
            "N1-DEPARTEMENT": "N1",
            "N2-FACULTE": "N2",
            "N3-RECTORAT": "N3",
        }
        for matricule, code in attendus.items():
            utilisateur = User.objects.get(matricule=matricule)
            self.assertIn(code, utilisateur.role_codes)

    def test_seed_demo_cree_le_module_et_le_groupe(self):
        call_command("seed_demo", stdout=StringIO())
        Module = apps.get_model("academic_structure", "Module")
        module = Module.objects.get(code="GL301")
        self.assertEqual(module.name, "Architecture logicielle")
        self.assertTrue(ModuleGroup.objects.filter(module=module, nom="Groupe 1").exists())
        self.assertGreater(Enrollment.objects.filter(groupe__module=module).count(), 0)

    def test_seed_demo_epingle_une_ressource(self):
        call_command("seed_demo", stdout=StringIO())

        epinglees = Resource.objects.filter(est_epingle=True)
        self.assertEqual(epinglees.count(), 1)
        self.assertEqual(epinglees.first().module.code, "GL301")
        self.assertEqual(Resource.objects.count(), 3)
        self.assertEqual(epinglees.first().nombre_versions, 1)

    def test_seed_demo_cree_une_ressource_programmee(self):
        call_command("seed_demo", stdout=StringIO())

        programmee = Resource.objects.get(titre=self.TITRE_PROGRAMME)
        self.assertEqual(programmee.module.code, "GL301")
        self.assertEqual(programmee.categorie.code, ResourceCategory.Code.TD)
        self.assertIsNotNone(programmee.disponible_a_partir_de)
        self.assertGreater(programmee.disponible_a_partir_de, timezone.now())
        self.assertIs(programmee.est_publie, False)
        self.assertEqual(programmee.nombre_versions, 1)
        self.assertEqual(programmee.version_actuelle.note_version, "Version initiale programmée")

    def test_seed_demo_cree_emploi_du_temps_et_presences(self):
        call_command("seed_demo", stdout=StringIO())
        ScheduleSession = apps.get_model("schedule", "ScheduleSession")
        Room = apps.get_model("schedule", "Room")
        AttendanceSession = apps.get_model("attendance", "AttendanceSession")
        Justification = apps.get_model("attendance", "Justification")

        # Kit CDC §7 : historique publie + brouillons a publier pendant la demo.
        publiees = ScheduleSession.objects.filter(status="PUBLISHED")
        self.assertGreater(publiees.count(), 0)
        self.assertGreater(
            publiees.values("module", "session_type", "group_label").distinct().count(), 1
        )
        self.assertTrue(ScheduleSession.objects.filter(status="DRAFT", module__code="GL305").exists())
        self.assertEqual(set(publiees.values_list("level", flat=True)), {3})
        self.assertTrue(Room.objects.get(code="SALLE-MNT").under_maintenance(publiees.first().date))
        self.assertGreaterEqual(AttendanceSession.objects.count(), 2)
        self.assertTrue(
            AttendanceSession.objects.filter(timetable_session_id__isnull=False).exists()
        )
        self.assertEqual(Justification.objects.filter(status="PENDING").count(), 1)

    def test_seed_demo_est_idempotent(self):
        call_command("seed_demo", stdout=StringIO())
        ScheduleSession = apps.get_model("schedule", "ScheduleSession")
        seances = ScheduleSession.objects.count()
        call_command("seed_demo", stdout=StringIO())
        self.assertEqual(ScheduleSession.objects.count(), seances)

        self.assertEqual(Resource.objects.count(), 3)
        self.assertEqual(Resource.objects.filter(est_epingle=True).count(), 1)
        self.assertEqual(Resource.objects.filter(titre=self.TITRE_PROGRAMME).count(), 1)
        self.assertEqual(Resource.objects.get(titre=self.TITRE_PROGRAMME).nombre_versions, 1)

    def test_enseignant_voit_la_ressource_programmee_non_publiee(self):
        call_command("seed_demo", stdout=StringIO())
        programmee = Resource.objects.get(titre=self.TITRE_PROGRAMME)
        module = programmee.module
        User = apps.get_model("authentication", "User")
        self.client.force_authenticate(User.objects.get(matricule="ENS-0042"))

        liste = self.client.get("/api/v1/resources/", {"module": module.pk})
        self.assertEqual(liste.status_code, 200)
        par_id = {item["id"]: item for item in liste.data}
        self.assertIn(programmee.pk, par_id)
        self.assertIs(par_id[programmee.pk]["est_publie"], False)

        detail = self.client.get(f"/api/v1/resources/{programmee.pk}/")
        self.assertEqual(detail.status_code, 200)
        self.assertIs(detail.data["est_publie"], False)

    def test_etudiant_inscrit_ne_voit_pas_la_ressource_programmee(self):
        call_command("seed_demo", stdout=StringIO())
        programmee = Resource.objects.get(titre=self.TITRE_PROGRAMME)
        module = programmee.module
        User = apps.get_model("authentication", "User")
        self.client.force_authenticate(User.objects.get(matricule="ETU-2026-014"))

        liste = self.client.get("/api/v1/resources/", {"module": module.pk})
        self.assertEqual(liste.status_code, 200)
        self.assertNotIn(programmee.pk, [item["id"] for item in liste.data])
        self.assertEqual(len(liste.data), 2)

        detail = self.client.get(f"/api/v1/resources/{programmee.pk}/")
        self.assertEqual(detail.status_code, 403)

        telechargement = self.client.get(
            f"/api/v1/resources/{programmee.pk}/versions/1/download/"
        )
        self.assertEqual(telechargement.status_code, 403)


class OrganisationApiTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        from access_control.testing import creer_utilisateur

        cls.utilisateur = creer_utilisateur("etudiant", "A1")

    def test_acces_anonyme_refuse(self):
        response = self.client.get("/api/v1/categories/")
        self.assertIn(response.status_code, (401, 403))

    def test_categories_exposees(self):
        self.client.force_authenticate(self.utilisateur)
        response = self.client.get("/api/v1/categories/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            sorted(item["nom"] for item in response.data),
            ["Annales", "Bibliographies", "Cours", "TD", "TP"],
        )

    def test_la_categorie_tp_est_disponible_dans_l_api(self):
        self.client.force_authenticate(self.utilisateur)
        response = self.client.get("/api/v1/categories/")
        self.assertEqual(response.status_code, 200)
        par_code = {item["code"]: item for item in response.data}
        self.assertIn("TP", par_code)
        self.assertEqual(par_code["TP"]["nom"], "TP")

    def test_le_module_vient_de_la_structure_academique(self):
        from access_control.testing import creer_module

        module = creer_module()
        self.client.force_authenticate(self.utilisateur)

        response = self.client.get("/api/v1/modules/")
        self.assertEqual(response.status_code, 200)
        lignes = response.data["results"] if isinstance(response.data, dict) else response.data
        self.assertIn(module.pk, [item["id"] for item in lignes])

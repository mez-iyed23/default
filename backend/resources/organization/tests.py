import atexit
import shutil
import tempfile
from io import StringIO

from django.contrib.auth.models import User
from django.core.management import call_command
from django.test import TestCase, override_settings
from rest_framework.test import APITestCase

from uploads.models import Resource

from .models import Module, Niveau, ResourceCategory, Specialite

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
class SeedDemoTests(TestCase):
    """Le jeu de démonstration crée une ressource épinglée (R-03 / épinglage)."""

    def test_seed_demo_epingle_une_ressource(self):
        call_command("seed_demo", stdout=StringIO())

        epinglees = Resource.objects.filter(est_epingle=True)
        self.assertEqual(epinglees.count(), 1)
        self.assertEqual(epinglees.first().module.code, "GL301")
        self.assertEqual(Resource.objects.count(), 2)
        self.assertEqual(epinglees.first().nombre_versions, 1)

    def test_seed_demo_est_idempotent(self):
        call_command("seed_demo", stdout=StringIO())
        call_command("seed_demo", stdout=StringIO())

        self.assertEqual(Resource.objects.count(), 2)
        self.assertEqual(Resource.objects.filter(est_epingle=True).count(), 1)


class OrganisationApiTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.utilisateur = User.objects.create_user("etudiant", password="motdepasse")
        specialite = Specialite.objects.create(code="GL", nom="Génie logiciel")
        niveau = Niveau.objects.create(specialite=specialite, code="L3", nom="Licence 3")
        Module.objects.create(
            niveau=niveau, code="GL301", nom="Architecture logicielle"
        )

    def test_acces_anonyme_refuse(self):
        response = self.client.get("/api/organization/modules/")
        self.assertIn(response.status_code, (401, 403))

    def test_modules_serialises(self):
        self.client.force_authenticate(self.utilisateur)
        response = self.client.get("/api/organization/modules/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data[0]["code"], "GL301")
        self.assertEqual(response.data[0]["specialite_code"], "GL")

    def test_categories_exposees(self):
        self.client.force_authenticate(self.utilisateur)
        response = self.client.get("/api/organization/categories/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            sorted(item["nom"] for item in response.data),
            ["Annales", "Bibliographies", "Cours", "TD", "TP"],
        )

    def test_la_categorie_tp_est_disponible_dans_l_api(self):
        self.client.force_authenticate(self.utilisateur)
        response = self.client.get("/api/organization/categories/")
        self.assertEqual(response.status_code, 200)
        par_code = {item["code"]: item for item in response.data}
        self.assertIn("TP", par_code)
        self.assertEqual(par_code["TP"]["nom"], "TP")

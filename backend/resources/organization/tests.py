from django.contrib.auth.models import User
from django.test import TestCase
from rest_framework.test import APITestCase

from .models import Module, Niveau, ResourceCategory, Specialite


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

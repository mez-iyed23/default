import atexit
import shutil
import tempfile

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from rest_framework.test import APITestCase

from organization.models import Module, Niveau, ResourceCategory, Specialite
from uploads.models import Resource

from .models import Enrollment, ModuleGroup, Role, UserRole

MEDIA_TEST = tempfile.mkdtemp(prefix="p4-m3-acces-")
atexit.register(shutil.rmtree, MEDIA_TEST, ignore_errors=True)


def pdf(nom: str = "cours.pdf"):
    return SimpleUploadedFile(nom, b"%PDF-1.4 contenu", content_type="application/pdf")


@override_settings(MEDIA_ROOT=MEDIA_TEST)
class ControleAccesModuleTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.enseignant = User.objects.create_user("enseignant", password="motdepasse")
        UserRole.objects.create(user=cls.enseignant, role=Role.ENSEIGNANT)

        cls.etudiant_inscrit = User.objects.create_user("inscrit", password="motdepasse")
        UserRole.objects.create(user=cls.etudiant_inscrit, role=Role.ETUDIANT)

        cls.etudiant_non_inscrit = User.objects.create_user("exclu", password="motdepasse")
        UserRole.objects.create(user=cls.etudiant_non_inscrit, role=Role.ETUDIANT)

        specialite = Specialite.objects.create(code="GL", nom="Génie logiciel")
        niveau = Niveau.objects.create(specialite=specialite, code="L3", nom="Licence 3")
        cls.module = Module.objects.create(
            niveau=niveau, code="GL301", nom="Architecture logicielle"
        )
        cls.categorie = ResourceCategory.objects.get(code=ResourceCategory.Code.COURS)

        groupe = ModuleGroup.objects.create(module=cls.module, nom="Groupe 1")
        Enrollment.objects.create(etudiant=cls.etudiant_inscrit, groupe=groupe)

    def _depot(self):
        return self.client.post(
            "/api/v1/resources/upload/",
            {
                "titre": "Chapitre 1",
                "module": self.module.pk,
                "categorie": self.categorie.pk,
                "fichier": pdf(),
            },
            format="multipart",
        )

    def test_etudiant_non_inscrit_recoit_403(self):
        self.client.force_authenticate(self.etudiant_non_inscrit)
        response = self.client.get("/api/v1/resources/", {"module": self.module.pk})
        self.assertEqual(response.status_code, 403)

    def test_etudiant_inscrit_peut_consulter(self):
        self.client.force_authenticate(self.etudiant_inscrit)
        response = self.client.get("/api/v1/resources/", {"module": self.module.pk})
        self.assertEqual(response.status_code, 200)

    def test_etudiant_inscrit_ne_peut_pas_deposer(self):
        self.client.force_authenticate(self.etudiant_inscrit)
        response = self._depot()
        self.assertEqual(response.status_code, 403)
        self.assertEqual(Resource.objects.count(), 0)

    def test_etudiant_non_inscrit_ne_peut_pas_deposer(self):
        self.client.force_authenticate(self.etudiant_non_inscrit)
        self.assertEqual(self._depot().status_code, 403)

    def test_enseignant_peut_deposer(self):
        self.client.force_authenticate(self.enseignant)
        response = self._depot()
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(Resource.objects.count(), 1)

    def test_enseignant_consulte_tout_module(self):
        self.client.force_authenticate(self.enseignant)
        response = self.client.get("/api/v1/resources/", {"module": self.module.pk})
        self.assertEqual(response.status_code, 200)

    def test_visiteur_anonyme_refuse(self):
        response = self.client.get("/api/v1/resources/", {"module": self.module.pk})
        self.assertIn(response.status_code, (401, 403))

    def test_module_absent_retourne_400(self):
        self.client.force_authenticate(self.etudiant_inscrit)
        self.assertEqual(self.client.get("/api/v1/resources/").status_code, 400)

    def test_acces_au_detail_dune_ressource_est_controle(self):
        self.client.force_authenticate(self.enseignant)
        resource_id = self._depot().data["id"]

        self.client.force_authenticate(self.etudiant_non_inscrit)
        response = self.client.get(f"/api/v1/resources/{resource_id}/")
        self.assertEqual(response.status_code, 403)

        self.client.force_authenticate(self.etudiant_inscrit)
        response = self.client.get(f"/api/v1/resources/{resource_id}/")
        self.assertEqual(response.status_code, 200)

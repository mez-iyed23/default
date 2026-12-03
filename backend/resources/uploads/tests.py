import atexit
import shutil
import tempfile

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from rest_framework.test import APITestCase

from access_control.models import Role, UserRole
from organization.models import Module, Niveau, ResourceCategory, Specialite

from .models import Resource

MEDIA_TEST = tempfile.mkdtemp(prefix="p4-m3-depots-")
atexit.register(shutil.rmtree, MEDIA_TEST, ignore_errors=True)


def fichier(nom: str, contenu: bytes = b"%PDF-1.4 contenu"):
    return SimpleUploadedFile(nom, contenu)


@override_settings(MEDIA_ROOT=MEDIA_TEST)
class ValidationDepotTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.enseignant = User.objects.create_user("enseignant", password="motdepasse")
        UserRole.objects.create(user=cls.enseignant, role=Role.ENSEIGNANT)
        specialite = Specialite.objects.create(code="GL", nom="Génie logiciel")
        niveau = Niveau.objects.create(specialite=specialite, code="L3", nom="Licence 3")
        cls.module = Module.objects.create(
            niveau=niveau, code="GL301", nom="Architecture logicielle"
        )
        cls.categorie = ResourceCategory.objects.get(code=ResourceCategory.Code.COURS)

    def setUp(self):
        self.client.force_authenticate(self.enseignant)

    def donnees(self, fichier_depose=None):
        return {
            "titre": "Chapitre 1",
            "description": "Introduction",
            "module": self.module.pk,
            "categorie": self.categorie.pk,
            "fichier": fichier_depose or fichier("cours.pdf"),
        }

    def test_pdf_accepte_et_premiere_version_creee(self):
        response = self.client.post("/api/resources/upload/", self.donnees(), format="multipart")
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data["nombre_versions"], 1)
        self.assertEqual(response.data["version_actuelle"]["version_number"], 1)
        self.assertEqual(response.data["version_actuelle"]["extension"], "pdf")
        self.assertEqual(Resource.objects.count(), 1)

    def test_formats_autorises_acceptes(self):
        for nom in ("cours.pdf", "diaporama.ppt", "diaporama.pptx", "video.mp4"):
            with self.subTest(nom=nom):
                response = self.client.post(
                    "/api/resources/upload/",
                    self.donnees(fichier(nom, b"contenu")),
                    format="multipart",
                )
                self.assertEqual(response.status_code, 201, response.data)

    def test_formats_non_autorises_refuses(self):
        for nom in ("notes.docx", "archive.zip", "script.py", "image.png"):
            with self.subTest(nom=nom):
                response = self.client.post(
                    "/api/resources/upload/",
                    self.donnees(fichier(nom, b"contenu")),
                    format="multipart",
                )
                self.assertEqual(response.status_code, 400)
                self.assertIn("fichier", response.data)
        self.assertEqual(Resource.objects.count(), 0)

    def test_fichier_vide_refuse(self):
        response = self.client.post(
            "/api/resources/upload/",
            self.donnees(fichier("vide.pdf", b"")),
            format="multipart",
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("fichier", response.data)

    @override_settings(RESOURCE_MAX_UPLOAD_BYTES=1024)
    def test_taille_maximale_appliquee(self):
        response = self.client.post(
            "/api/resources/upload/",
            self.donnees(fichier("gros.pdf", b"x" * 1025)),
            format="multipart",
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("fichier", response.data)

    @override_settings(RESOURCE_MAX_UPLOAD_BYTES=1024)
    def test_fichier_sous_la_limite_accepte(self):
        response = self.client.post(
            "/api/resources/upload/",
            self.donnees(fichier("petit.pdf", b"x" * 1024)),
            format="multipart",
        )
        self.assertEqual(response.status_code, 201, response.data)

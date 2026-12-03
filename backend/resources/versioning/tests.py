import atexit
import shutil
import tempfile

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from rest_framework.test import APITestCase

from access_control.models import Role, UserRole
from organization.models import Module, Niveau, ResourceCategory, Specialite
from uploads.models import Resource

MEDIA_TEST = tempfile.mkdtemp(prefix="p4-m3-versionnement-")
atexit.register(shutil.rmtree, MEDIA_TEST, ignore_errors=True)


def pdf(contenu: bytes, nom: str = "cours.pdf"):
    return SimpleUploadedFile(nom, contenu, content_type="application/pdf")


@override_settings(MEDIA_ROOT=MEDIA_TEST)
class HistoriqueDeVersionsTests(APITestCase):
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

    def _deposer(self):
        response = self.client.post(
            "/api/resources/upload/",
            {
                "titre": "Chapitre 1",
                "module": self.module.pk,
                "categorie": self.categorie.pk,
                "fichier": pdf(b"version 1"),
            },
            format="multipart",
        )
        self.assertEqual(response.status_code, 201, response.data)
        return response.data["id"]

    def test_nouveau_depot_cree_une_version_sans_ecraser_les_precedentes(self):
        resource_id = self._deposer()

        for contenu, numero_attendu in ((b"version 2", 2), (b"version 3", 3)):
            response = self.client.post(
                f"/api/resources/{resource_id}/versions/",
                {"fichier": pdf(contenu)},
                format="multipart",
            )
            self.assertEqual(response.status_code, 201, response.data)
            self.assertEqual(response.data["version_number"], numero_attendu)

        resource = Resource.objects.get(pk=resource_id)
        versions = list(resource.versions.order_by("version_number"))

        self.assertEqual([v.version_number for v in versions], [1, 2, 3])
        self.assertEqual(resource.version_actuelle.version_number, 3)
        self.assertEqual(resource.nombre_versions, 3)

        # Les fichiers précédents sont toujours présents et inchangés.
        with versions[0].fichier.open("rb") as fichier_v1:
            self.assertEqual(fichier_v1.read(), b"version 1")
        with versions[1].fichier.open("rb") as fichier_v2:
            self.assertEqual(fichier_v2.read(), b"version 2")

        # Chemins de stockage distincts + horodatages croissants.
        self.assertEqual(len({v.fichier.name for v in versions}), 3)
        self.assertLessEqual(versions[0].created_at, versions[1].created_at)
        self.assertLessEqual(versions[1].created_at, versions[2].created_at)
        for version in versions:
            self.assertIsNotNone(version.created_at)

        # Historique exposé par l'API, de la plus récente à la plus ancienne.
        historique = self.client.get(f"/api/resources/{resource_id}/versions/")
        self.assertEqual(historique.status_code, 200)
        self.assertEqual(
            [item["version_number"] for item in historique.data], [3, 2, 1]
        )

    def test_version_refuse_un_format_non_autorise(self):
        resource_id = self._deposer()
        response = self.client.post(
            f"/api/resources/{resource_id}/versions/",
            {"fichier": SimpleUploadedFile("notes.docx", b"contenu")},
            format="multipart",
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(Resource.objects.get(pk=resource_id).nombre_versions, 1)

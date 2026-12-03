import atexit
import shutil
import tempfile

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connection
from django.test import override_settings
from django.test.utils import CaptureQueriesContext
from rest_framework.test import APITestCase

from access_control.models import Enrollment, ModuleGroup, Role, UserRole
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


@override_settings(MEDIA_ROOT=MEDIA_TEST)
class TelechargementProtegeTests(APITestCase):
    """Le fichier n'est accessible que via un endpoint authentifié (R-03)."""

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

    def setUp(self):
        self.client.force_authenticate(self.enseignant)
        self.resource_id = self._deposer()
        self.version = Resource.objects.get(pk=self.resource_id).version_actuelle
        self.url = f"/api/resources/{self.resource_id}/versions/1/download/"

    def _deposer(self):
        response = self.client.post(
            "/api/resources/upload/",
            {
                "titre": "Chapitre 1",
                "module": self.module.pk,
                "categorie": self.categorie.pk,
                "fichier": pdf(b"contenu protege"),
            },
            format="multipart",
        )
        self.assertEqual(response.status_code, 201, response.data)
        return response.data["id"]

    def test_etudiant_non_inscrit_recoit_403(self):
        self.client.force_authenticate(self.etudiant_non_inscrit)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 403)

    def test_etudiant_inscrit_telecharge_le_fichier(self):
        self.client.force_authenticate(self.etudiant_inscrit)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(b"".join(response.streaming_content), b"contenu protege")
        self.assertIn("attachment", response["Content-Disposition"])
        self.assertEqual(response["Cache-Control"], "private, no-store")

    def test_enseignant_telecharge_le_fichier(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)

    def test_visiteur_anonyme_refuse(self):
        self.client.force_authenticate(None)
        response = self.client.get(self.url)
        self.assertIn(response.status_code, (401, 403))

    def test_l_url_media_directe_n_est_plus_servie(self):
        self.client.force_authenticate(self.etudiant_non_inscrit)
        response = self.client.get(f"/media/{self.version.fichier.name}")
        self.assertEqual(response.status_code, 404)

    def test_version_inexistante_retourne_404(self):
        self.client.force_authenticate(self.etudiant_inscrit)
        response = self.client.get(f"/api/resources/{self.resource_id}/versions/99/download/")
        self.assertEqual(response.status_code, 404)

    def test_historique_expose_l_endpoint_protege(self):
        self.client.force_authenticate(self.etudiant_inscrit)
        response = self.client.get(f"/api/resources/{self.resource_id}/versions/")
        self.assertEqual(response.status_code, 200)
        self.assertIn(self.url, response.data[0]["fichier_url"])
        self.assertNotIn("/media/", response.data[0]["fichier_url"])


@override_settings(MEDIA_ROOT=MEDIA_TEST)
class StatistiquesConsultationTests(APITestCase):
    """R-05 : téléchargements comptés, taux de visualisation et accès enseignant."""

    @classmethod
    def setUpTestData(cls):
        cls.enseignant = User.objects.create_user("prof", password="motdepasse")
        UserRole.objects.create(user=cls.enseignant, role=Role.ENSEIGNANT)

        cls.etudiant_1 = User.objects.create_user("lina", password="motdepasse")
        cls.etudiant_2 = User.objects.create_user("omar", password="motdepasse")
        cls.etudiant_non_inscrit = User.objects.create_user("sami", password="motdepasse")
        for etudiant in (cls.etudiant_1, cls.etudiant_2, cls.etudiant_non_inscrit):
            UserRole.objects.create(user=etudiant, role=Role.ETUDIANT)

        specialite = Specialite.objects.create(code="GL", nom="Génie logiciel")
        niveau = Niveau.objects.create(specialite=specialite, code="L3", nom="Licence 3")
        cls.module = Module.objects.create(
            niveau=niveau, code="GL301", nom="Architecture logicielle"
        )
        cls.categorie = ResourceCategory.objects.get(code=ResourceCategory.Code.COURS)

        groupe = ModuleGroup.objects.create(module=cls.module, nom="Groupe 1")
        Enrollment.objects.create(etudiant=cls.etudiant_1, groupe=groupe)
        Enrollment.objects.create(etudiant=cls.etudiant_2, groupe=groupe)

    def setUp(self):
        self.client.force_authenticate(self.enseignant)
        depot = self.client.post(
            "/api/resources/upload/",
            {
                "titre": "Chapitre 1",
                "module": self.module.pk,
                "categorie": self.categorie.pk,
                "fichier": pdf(b"version 1"),
            },
            format="multipart",
        )
        self.assertEqual(depot.status_code, 201, depot.data)
        self.resource_id = depot.data["id"]

        seconde = self.client.post(
            f"/api/resources/{self.resource_id}/versions/",
            {"fichier": pdf(b"version 2")},
            format="multipart",
        )
        self.assertEqual(seconde.status_code, 201, seconde.data)

    def _telecharger(self, utilisateur, version=1):
        self.client.force_authenticate(utilisateur)
        return self.client.get(
            f"/api/resources/{self.resource_id}/versions/{version}/download/"
        )

    def _stats(self):
        self.client.force_authenticate(self.enseignant)
        reponse = self.client.get(f"/api/resources/{self.resource_id}/stats/")
        self.assertEqual(reponse.status_code, 200, reponse.data)
        return reponse.data

    def test_stats_initiales_a_zero(self):
        stats = self._stats()
        self.assertEqual(stats["resource_id"], self.resource_id)
        self.assertEqual(stats["titre"], "Chapitre 1")
        self.assertEqual(stats["total_telechargements"], 0)
        self.assertEqual(stats["etudiants_uniques"], 0)
        self.assertEqual(stats["total_etudiants_inscrits"], 2)
        self.assertEqual(stats["taux_visualisation"], 0.0)
        self.assertEqual(
            stats["par_version"],
            [
                {"version": "v1", "telechargements": 0},
                {"version": "v2", "telechargements": 0},
            ],
        )

    def test_telechargement_autorise_incremente_les_compteurs(self):
        reponse = self._telecharger(self.etudiant_1)
        self.assertEqual(reponse.status_code, 200)
        b"".join(reponse.streaming_content)

        stats = self._stats()
        self.assertEqual(stats["total_telechargements"], 1)
        self.assertEqual(stats["etudiants_uniques"], 1)
        self.assertEqual(stats["total_etudiants_inscrits"], 2)
        self.assertEqual(stats["taux_visualisation"], 50.0)
        self.assertEqual(
            stats["par_version"],
            [
                {"version": "v1", "telechargements": 1},
                {"version": "v2", "telechargements": 0},
            ],
        )

    def test_telechargements_repetes_du_meme_etudiant_ne_gonflent_pas_le_taux(self):
        for _ in range(3):
            self.assertEqual(self._telecharger(self.etudiant_1, 1).status_code, 200)
        self.assertEqual(self._telecharger(self.etudiant_1, 2).status_code, 200)

        stats = self._stats()
        self.assertEqual(stats["total_telechargements"], 4)
        self.assertEqual(stats["etudiants_uniques"], 1)
        self.assertEqual(stats["taux_visualisation"], 50.0)
        self.assertEqual(
            stats["par_version"],
            [
                {"version": "v1", "telechargements": 3},
                {"version": "v2", "telechargements": 1},
            ],
        )

    def test_deux_etudiants_inscrits_atteignent_cent_pourcent(self):
        self.assertEqual(self._telecharger(self.etudiant_1).status_code, 200)
        self.assertEqual(self._telecharger(self.etudiant_2).status_code, 200)

        stats = self._stats()
        self.assertEqual(stats["etudiants_uniques"], 2)
        self.assertEqual(stats["taux_visualisation"], 100.0)

    def test_enseignant_compte_dans_le_total_mais_pas_comme_etudiant(self):
        self.assertEqual(self._telecharger(self.enseignant).status_code, 200)

        stats = self._stats()
        self.assertEqual(stats["total_telechargements"], 1)
        self.assertEqual(stats["etudiants_uniques"], 0)
        self.assertEqual(stats["taux_visualisation"], 0.0)

    def test_telechargement_refuse_n_est_pas_compte(self):
        self.assertEqual(self._telecharger(self.etudiant_non_inscrit).status_code, 403)
        self.assertEqual(self._stats()["total_telechargements"], 0)

    def test_etudiant_ne_peut_pas_consulter_les_stats(self):
        self.client.force_authenticate(self.etudiant_1)
        reponse = self.client.get(f"/api/resources/{self.resource_id}/stats/")
        self.assertEqual(reponse.status_code, 403)

    def test_etudiant_non_inscrit_ne_peut_pas_consulter_les_stats(self):
        self.client.force_authenticate(self.etudiant_non_inscrit)
        reponse = self.client.get(f"/api/resources/{self.resource_id}/stats/")
        self.assertEqual(reponse.status_code, 403)

    def test_visiteur_anonyme_refuse_sur_les_stats(self):
        self.client.force_authenticate(None)
        reponse = self.client.get(f"/api/resources/{self.resource_id}/stats/")
        self.assertIn(reponse.status_code, (401, 403))

    def test_stats_ressource_inexistante_retourne_404(self):
        self.client.force_authenticate(self.enseignant)
        self.assertEqual(self.client.get("/api/resources/9999/stats/").status_code, 404)

    def test_statistiques_exposees_au_enseignant_seulement(self):
        self.assertEqual(self._telecharger(self.etudiant_1).status_code, 200)

        self.client.force_authenticate(self.enseignant)
        liste = self.client.get("/api/resources/", {"module": self.module.pk})
        self.assertEqual(liste.status_code, 200)
        self.assertIn("statistiques", liste.data[0])
        self.assertEqual(liste.data[0]["statistiques"]["total_telechargements"], 1)

        detail_enseignant = self.client.get(f"/api/resources/{self.resource_id}/")
        self.assertIn("statistiques", detail_enseignant.data)

        self.client.force_authenticate(self.etudiant_1)
        detail_etudiant = self.client.get(f"/api/resources/{self.resource_id}/")
        self.assertEqual(detail_etudiant.status_code, 200)
        self.assertNotIn("statistiques", detail_etudiant.data)

        liste_etudiant = self.client.get("/api/resources/", {"module": self.module.pk})
        self.assertEqual(liste_etudiant.status_code, 200)
        self.assertNotIn("statistiques", liste_etudiant.data[0])

    def test_liste_enseignant_garde_un_nombre_de_requetes_constant(self):
        self.client.force_authenticate(self.enseignant)

        def compter_requetes():
            with CaptureQueriesContext(connection) as contexte:
                reponse = self.client.get("/api/resources/", {"module": self.module.pk})
            self.assertEqual(reponse.status_code, 200)
            return len(contexte.captured_queries)

        une_ressource = compter_requetes()

        for titre in ("Chapitre 2", "Chapitre 3"):
            depot = self.client.post(
                "/api/resources/upload/",
                {
                    "titre": titre,
                    "module": self.module.pk,
                    "categorie": self.categorie.pk,
                    "fichier": pdf(b"version 1"),
                },
                format="multipart",
            )
            self.assertEqual(depot.status_code, 201, depot.data)
            seconde = self.client.post(
                f"/api/resources/{depot.data['id']}/versions/",
                {"fichier": pdf(b"version 2")},
                format="multipart",
            )
            self.assertEqual(seconde.status_code, 201, seconde.data)

        self.assertEqual(len(self.client.get("/api/resources/", {"module": self.module.pk}).data), 3)
        self.assertEqual(compter_requetes(), une_ressource)

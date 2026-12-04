"""Contrat HTTP du module ressources (M3) exposé sous ``/api/v1/``.

Ces tests couvrent les routes que le frontend appelle réellement
(``frontend/src/services/resourcesApi.js``) : taxonomie, CRUD des ressources,
statistiques, questions/réponses, CSRF et déconnexion par jeton.
"""

import atexit
import shutil
import tempfile

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from access_control.models import Enrollment, ModuleGroup, Role, UserRole
from forum.models import ForumThread
from organization.models import Module, Niveau, ResourceCategory, Specialite
from uploads.models import Resource
from versioning.models import ResourceVersion

MEDIA_TEST = tempfile.mkdtemp(prefix="p4-m3-v1-")
atexit.register(shutil.rmtree, MEDIA_TEST, ignore_errors=True)


def fichier(nom: str = "cours.pdf", contenu: bytes = b"%PDF-1.4 contenu"):
    return SimpleUploadedFile(nom, contenu)


@override_settings(MEDIA_ROOT=MEDIA_TEST)
class ContratApiV1Tests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.enseignant = User.objects.create_user("prof", password="motdepasse")
        UserRole.objects.create(user=cls.enseignant, role=Role.ENSEIGNANT)

        cls.etudiant = User.objects.create_user("lina", password="motdepasse")
        cls.externe = User.objects.create_user("sami", password="motdepasse")
        for compte in (cls.etudiant, cls.externe):
            UserRole.objects.create(user=compte, role=Role.ETUDIANT)

        specialite = Specialite.objects.create(code="GL", nom="Génie logiciel")
        niveau = Niveau.objects.create(specialite=specialite, code="L3", nom="Licence 3")
        cls.module = Module.objects.create(
            niveau=niveau, code="GL301", nom="Architecture logicielle"
        )
        cls.categorie = ResourceCategory.objects.get(code=ResourceCategory.Code.COURS)

        groupe = ModuleGroup.objects.create(module=cls.module, nom="Groupe 1")
        Enrollment.objects.create(etudiant=cls.etudiant, groupe=groupe)

    def setUp(self):
        self.client.force_authenticate(self.enseignant)

    def _deposer(self, titre="Chapitre 1"):
        reponse = self.client.post(
            "/api/v1/resources/upload/",
            {
                "titre": titre,
                "description": "Introduction",
                "module": self.module.pk,
                "categorie": self.categorie.pk,
                "fichier": fichier(),
            },
            format="multipart",
        )
        self.assertEqual(reponse.status_code, 201, reponse.data)
        return reponse.data

    def test_taxonomie_disponible_sous_api_v1(self):
        modules = self.client.get("/api/v1/modules/")
        self.assertEqual(modules.status_code, 200, modules.data)
        self.assertEqual([item["code"] for item in modules.data], ["GL301"])

        categories = self.client.get("/api/v1/categories/")
        self.assertEqual(categories.status_code, 200, categories.data)
        self.assertIn("COURS", [item["code"] for item in categories.data])

    def test_liste_des_ressources_du_module(self):
        self._deposer()

        reponse = self.client.get("/api/v1/resources/", {"module": self.module.pk})
        self.assertEqual(reponse.status_code, 200, reponse.data)
        self.assertEqual(len(reponse.data), 1)
        self.assertEqual(reponse.data[0]["module_code"], "GL301")

    def test_detail_et_versions_sous_api_v1(self):
        resource = self._deposer()

        detail = self.client.get(f"/api/v1/resources/{resource['id']}/")
        self.assertEqual(detail.status_code, 200, detail.data)

        versions = self.client.get(f"/api/v1/resources/{resource['id']}/versions/")
        self.assertEqual(versions.status_code, 200, versions.data)
        self.assertEqual(versions.data[0]["version_number"], 1)
        self.assertIn("/api/v1/resources/", versions.data[0]["fichier_url"])

    def test_suppression_reservee_aux_enseignants(self):
        resource = self._deposer()
        self.client.force_authenticate(self.etudiant)

        reponse = self.client.delete(f"/api/v1/resources/{resource['id']}/")
        self.assertEqual(reponse.status_code, 403)
        self.assertTrue(Resource.objects.filter(pk=resource["id"]).exists())

    def test_enseignant_supprime_la_ressource_et_ses_fichiers(self):
        resource = self._deposer()
        chemin = ResourceVersion.objects.get(resource_id=resource["id"]).fichier.name
        stockage = ResourceVersion.objects.get(resource_id=resource["id"]).fichier.storage
        self.assertTrue(stockage.exists(chemin))

        reponse = self.client.delete(f"/api/v1/resources/{resource['id']}/")
        self.assertEqual(reponse.status_code, 204)
        self.assertFalse(Resource.objects.filter(pk=resource["id"]).exists())
        self.assertFalse(ResourceVersion.objects.filter(resource_id=resource["id"]).exists())
        self.assertFalse(stockage.exists(chemin))

        self.assertEqual(
            self.client.get(f"/api/v1/resources/{resource['id']}/").status_code, 404
        )

    def test_statistiques_alias_frontend(self):
        resource = self._deposer()

        reponse = self.client.get(f"/api/v1/resources/{resource['id']}/statistiques/")
        self.assertEqual(reponse.status_code, 200, reponse.data)
        self.assertEqual(reponse.data["resource_id"], resource["id"])
        self.assertIn("par_version", reponse.data)

        self.client.force_authenticate(self.etudiant)
        refuse = self.client.get(f"/api/v1/resources/{resource['id']}/statistiques/")
        self.assertEqual(refuse.status_code, 403)

    def test_questions_et_repondre_sur_une_ressource(self):
        resource = self._deposer()
        self.client.force_authenticate(self.etudiant)

        question = self.client.post(
            f"/api/v1/resources/{resource['id']}/questions/",
            {"titre": "Où est le corrigé ?", "contenu": "Bonjour, le corrigé est-il publié ?"},
            format="json",
        )
        self.assertEqual(question.status_code, 201, question.data)
        self.assertEqual(question.data["auteur_role"], "A1")

        liste = self.client.get(f"/api/v1/resources/{resource['id']}/questions/")
        self.assertEqual(liste.status_code, 200, liste.data)
        self.assertEqual(len(liste.data), 1)

        self.client.force_authenticate(self.enseignant)
        reponse = self.client.post(
            f"/api/v1/resources/questions/{question.data['id']}/repondre/",
            {"contenu": "Il sera publié vendredi."},
            format="json",
        )
        self.assertEqual(reponse.status_code, 201, reponse.data)
        self.assertIs(reponse.data["est_reponse_enseignant"], True)

    def test_etudiant_non_inscrit_refuse_sur_les_questions(self):
        resource = self._deposer()
        self.client.force_authenticate(self.externe)

        reponse = self.client.get(f"/api/v1/resources/{resource['id']}/questions/")
        self.assertEqual(reponse.status_code, 403)
        self.assertFalse(ForumThread.objects.exists())

    def test_csrf_pose_le_cookie(self):
        self.client.force_authenticate(None)
        reponse = self.client.get("/api/v1/auth/csrf/")
        self.assertEqual(reponse.status_code, 200, reponse.data)
        self.assertIn("csrftoken", reponse.cookies)

    def test_deconnexion_avec_jeton(self):
        token = Token.objects.create(user=self.enseignant)
        self.client.force_authenticate(None)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")

        reponse = self.client.post("/api/v1/auth/logout/")
        self.assertEqual(reponse.status_code, 204, reponse.data)
        self.assertFalse(Token.objects.filter(key=token.key).exists())

    def test_preflight_cors_pour_l_origine_du_frontend(self):
        self.client.force_authenticate(None)
        reponse = self.client.options(
            "/api/v1/resources/",
            HTTP_ORIGIN="http://127.0.0.1:5173",
            HTTP_ACCESS_CONTROL_REQUEST_METHOD="POST",
            HTTP_ACCESS_CONTROL_REQUEST_HEADERS="content-type,authorization",
        )
        self.assertEqual(reponse.status_code, 204)
        self.assertEqual(reponse["Access-Control-Allow-Origin"], "http://127.0.0.1:5173")
        self.assertEqual(reponse["Access-Control-Allow-Credentials"], "true")
        self.assertIn("POST", reponse["Access-Control-Allow-Methods"])

    def test_pas_de_cors_pour_une_origine_inconnue(self):
        self.client.force_authenticate(None)
        reponse = self.client.get(
            "/api/v1/modules/", HTTP_ORIGIN="http://exemple.test"
        )
        self.assertNotIn("Access-Control-Allow-Origin", reponse)

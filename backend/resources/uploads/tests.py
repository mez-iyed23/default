import atexit
import shutil
import tempfile
from datetime import timedelta

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APITestCase

from access_control.models import Enrollment, ModuleGroup, Role, UserRole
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


@override_settings(MEDIA_ROOT=MEDIA_TEST)
class EpinglageRessourceTests(APITestCase):
    """Épinglage : réservé aux A2/staff, les ressources épinglées en tête de liste."""

    @classmethod
    def setUpTestData(cls):
        cls.enseignant = User.objects.create_user("prof", password="motdepasse")
        UserRole.objects.create(user=cls.enseignant, role=Role.ENSEIGNANT)

        cls.staff = User.objects.create_user(
            "admin", password="motdepasse", is_staff=True
        )

        cls.etudiant = User.objects.create_user("lina", password="motdepasse")
        cls.etudiant_non_inscrit = User.objects.create_user("sami", password="motdepasse")
        for etudiant in (cls.etudiant, cls.etudiant_non_inscrit):
            UserRole.objects.create(user=etudiant, role=Role.ETUDIANT)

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

    def _deposer(self, titre="Chapitre 1", epingle=None):
        donnees = {
            "titre": titre,
            "module": self.module.pk,
            "categorie": self.categorie.pk,
            "fichier": fichier("cours.pdf"),
        }
        if epingle is not None:
            donnees["est_epingle"] = epingle
        return self.client.post("/api/resources/upload/", donnees, format="multipart")

    def _url_epinglage(self, resource_id):
        return f"/api/resources/{resource_id}/epingle/"

    def test_ressource_non_epinglee_par_defaut(self):
        depot = self._deposer()
        self.assertEqual(depot.status_code, 201, depot.data)
        self.assertIs(depot.data["est_epingle"], False)
        self.assertIs(Resource.objects.get(pk=depot.data["id"]).est_epingle, False)

        detail = self.client.get(f"/api/resources/{depot.data['id']}/")
        self.assertEqual(detail.status_code, 200)
        self.assertIs(detail.data["est_epingle"], False)

    def test_depot_avec_epingle_vrai(self):
        depot = self._deposer(epingle=True)
        self.assertEqual(depot.status_code, 201, depot.data)
        self.assertIs(depot.data["est_epingle"], True)
        self.assertIs(Resource.objects.get(pk=depot.data["id"]).est_epingle, True)

    def test_enseignant_epingle_et_depingle_avec_valeur_explicite(self):
        resource_id = self._deposer().data["id"]

        epingle = self.client.patch(
            self._url_epinglage(resource_id), {"est_epingle": True}, format="json"
        )
        self.assertEqual(epingle.status_code, 200, epingle.data)
        self.assertIs(epingle.data["est_epingle"], True)
        self.assertIs(Resource.objects.get(pk=resource_id).est_epingle, True)

        desepingle = self.client.patch(
            self._url_epinglage(resource_id), {"est_epingle": False}, format="json"
        )
        self.assertEqual(desepingle.status_code, 200, desepingle.data)
        self.assertIs(desepingle.data["est_epingle"], False)
        self.assertIs(Resource.objects.get(pk=resource_id).est_epingle, False)

    def test_enseignant_bascule_sans_valeur_fournie(self):
        resource_id = self._deposer().data["id"]

        premier = self.client.patch(
            self._url_epinglage(resource_id), {}, format="json"
        )
        self.assertEqual(premier.status_code, 200, premier.data)
        self.assertIs(premier.data["est_epingle"], True)

        second = self.client.patch(self._url_epinglage(resource_id), {}, format="json")
        self.assertEqual(second.status_code, 200, second.data)
        self.assertIs(second.data["est_epingle"], False)

    def test_staff_peut_epingler(self):
        resource_id = self._deposer().data["id"]
        self.client.force_authenticate(self.staff)

        reponse = self.client.patch(
            self._url_epinglage(resource_id), {"est_epingle": True}, format="json"
        )
        self.assertEqual(reponse.status_code, 200, reponse.data)
        self.assertIs(reponse.data["est_epingle"], True)

    def test_etudiant_inscrit_ne_peut_pas_epingler(self):
        resource_id = self._deposer().data["id"]
        self.client.force_authenticate(self.etudiant)

        explicite = self.client.patch(
            self._url_epinglage(resource_id), {"est_epingle": True}, format="json"
        )
        self.assertEqual(explicite.status_code, 403)

        bascule = self.client.patch(self._url_epinglage(resource_id), {}, format="json")
        self.assertEqual(bascule.status_code, 403)

        self.assertIs(Resource.objects.get(pk=resource_id).est_epingle, False)

    def test_etudiant_non_inscrit_ne_peut_pas_epingler(self):
        resource_id = self._deposer().data["id"]
        self.client.force_authenticate(self.etudiant_non_inscrit)

        reponse = self.client.patch(
            self._url_epinglage(resource_id), {"est_epingle": True}, format="json"
        )
        self.assertEqual(reponse.status_code, 403)

    def test_visiteur_anonyme_refuse(self):
        resource_id = self._deposer().data["id"]
        self.client.force_authenticate(None)

        reponse = self.client.patch(
            self._url_epinglage(resource_id), {"est_epingle": True}, format="json"
        )
        self.assertIn(reponse.status_code, (401, 403))

    def test_ressource_inexistante_retourne_404(self):
        reponse = self.client.patch(
            self._url_epinglage(9999), {"est_epingle": True}, format="json"
        )
        self.assertEqual(reponse.status_code, 404)

    def test_valeur_non_booleenne_refusee(self):
        resource_id = self._deposer().data["id"]

        reponse = self.client.patch(
            self._url_epinglage(resource_id), {"est_epingle": "peut-être"}, format="json"
        )
        self.assertEqual(reponse.status_code, 400)
        self.assertIn("est_epingle", reponse.data)
        self.assertIs(Resource.objects.get(pk=resource_id).est_epingle, False)

    def test_liste_place_les_ressources_epinglees_en_tete(self):
        maintenant = timezone.now()

        ancienne_epinglee = Resource.objects.create(
            titre="Ancienne épinglée",
            module=self.module,
            categorie=self.categorie,
            uploaded_by=self.enseignant,
            est_epingle=True,
        )
        Resource.objects.filter(pk=ancienne_epinglee.pk).update(
            created_at=maintenant - timedelta(days=3)
        )

        recente_non_epinglee = Resource.objects.create(
            titre="Récente non épinglée",
            module=self.module,
            categorie=self.categorie,
            uploaded_by=self.enseignant,
        )
        Resource.objects.filter(pk=recente_non_epinglee.pk).update(created_at=maintenant)

        moyenne_non_epinglee = Resource.objects.create(
            titre="Moyenne non épinglée",
            module=self.module,
            categorie=self.categorie,
            uploaded_by=self.enseignant,
        )
        Resource.objects.filter(pk=moyenne_non_epinglee.pk).update(
            created_at=maintenant - timedelta(days=2)
        )

        reponse = self.client.get("/api/resources/", {"module": self.module.pk})
        self.assertEqual(reponse.status_code, 200, reponse.data)
        self.assertEqual(
            [item["id"] for item in reponse.data],
            [ancienne_epinglee.pk, recente_non_epinglee.pk, moyenne_non_epinglee.pk],
        )
        self.assertIs(reponse.data[0]["est_epingle"], True)
        self.assertIs(reponse.data[1]["est_epingle"], False)

    def test_etudiant_inscrit_voit_les_epinglees_en_tete(self):
        epinglee = Resource.objects.create(
            titre="Épinglée",
            module=self.module,
            categorie=self.categorie,
            uploaded_by=self.enseignant,
            est_epingle=True,
        )
        recente = Resource.objects.create(
            titre="Récente",
            module=self.module,
            categorie=self.categorie,
            uploaded_by=self.enseignant,
        )
        Resource.objects.filter(pk=epinglee.pk).update(
            created_at=timezone.now() - timedelta(days=1)
        )

        self.client.force_authenticate(self.etudiant)
        reponse = self.client.get("/api/resources/", {"module": self.module.pk})
        self.assertEqual(reponse.status_code, 200, reponse.data)
        self.assertEqual([item["id"] for item in reponse.data], [epinglee.pk, recente.pk])
        self.assertIs(reponse.data[0]["est_epingle"], True)
        self.assertNotIn("statistiques", reponse.data[0])

    def _deux_ressources(self):
        epinglee = Resource.objects.create(
            titre="Ancienne épinglée",
            module=self.module,
            categorie=self.categorie,
            uploaded_by=self.enseignant,
            est_epingle=True,
        )
        Resource.objects.filter(pk=epinglee.pk).update(
            created_at=timezone.now() - timedelta(days=2)
        )
        recente = Resource.objects.create(
            titre="Récente non épinglée",
            module=self.module,
            categorie=self.categorie,
            uploaded_by=self.enseignant,
        )
        return epinglee, recente

    def test_filtre_epingle_vrai(self):
        epinglee, _ = self._deux_ressources()

        reponse = self.client.get(
            "/api/resources/", {"module": self.module.pk, "epingle": "true"}
        )
        self.assertEqual(reponse.status_code, 200, reponse.data)
        self.assertEqual([item["id"] for item in reponse.data], [epinglee.pk])
        self.assertIs(reponse.data[0]["est_epingle"], True)

    def test_filtre_epingle_faux(self):
        _, recente = self._deux_ressources()

        reponse = self.client.get(
            "/api/resources/", {"module": self.module.pk, "epingle": "false"}
        )
        self.assertEqual(reponse.status_code, 200, reponse.data)
        self.assertEqual([item["id"] for item in reponse.data], [recente.pk])

    def test_filtre_epingle_absent_ou_vide_ignore(self):
        self._deux_ressources()

        for parametres in (
            {"module": self.module.pk},
            {"module": self.module.pk, "epingle": ""},
        ):
            with self.subTest(parametres=parametres):
                reponse = self.client.get("/api/resources/", parametres)
                self.assertEqual(reponse.status_code, 200, reponse.data)
                self.assertEqual(len(reponse.data), 2)

    def test_filtre_epingle_invalide_refuse(self):
        reponse = self.client.get(
            "/api/resources/", {"module": self.module.pk, "epingle": "peut-être"}
        )
        self.assertEqual(reponse.status_code, 400)
        self.assertIn("epingle", reponse.data)


@override_settings(MEDIA_ROOT=MEDIA_TEST)
class PublicationPlanifieeTests(APITestCase):
    """Publication planifiée : une ressource à venir reste invisible pour les A1."""

    MESSAGE = "Cette ressource n'est pas encore disponible."

    @classmethod
    def setUpTestData(cls):
        cls.enseignant = User.objects.create_user("prof", password="motdepasse")
        UserRole.objects.create(user=cls.enseignant, role=Role.ENSEIGNANT)

        cls.etudiant = User.objects.create_user("lina", password="motdepasse")
        cls.etudiant_non_inscrit = User.objects.create_user("sami", password="motdepasse")
        for etudiant in (cls.etudiant, cls.etudiant_non_inscrit):
            UserRole.objects.create(user=etudiant, role=Role.ETUDIANT)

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

    def _futur(self):
        return (timezone.now() + timedelta(days=2)).isoformat()

    def _deposer(self, disponible_a_partir_de=None, titre="Chapitre planifié"):
        donnees = {
            "titre": titre,
            "module": self.module.pk,
            "categorie": self.categorie.pk,
            "fichier": fichier("cours.pdf"),
        }
        if disponible_a_partir_de is not None:
            donnees["disponible_a_partir_de"] = disponible_a_partir_de
        return self.client.post("/api/resources/upload/", donnees, format="multipart")

    def test_publication_immediate_par_defaut(self):
        depot = self._deposer(titre="Chapitre 1")
        self.assertEqual(depot.status_code, 201, depot.data)
        self.assertIsNone(depot.data["disponible_a_partir_de"])
        self.assertIs(depot.data["est_publie"], True)

        self.client.force_authenticate(self.etudiant)
        liste = self.client.get("/api/resources/", {"module": self.module.pk})
        self.assertEqual([item["id"] for item in liste.data], [depot.data["id"]])

    def test_date_planifiee_est_acceptee_et_non_publiee(self):
        date = self._futur()
        depot = self._deposer(disponible_a_partir_de=date)
        self.assertEqual(depot.status_code, 201, depot.data)
        self.assertIsNotNone(depot.data["disponible_a_partir_de"])
        self.assertIs(depot.data["est_publie"], False)

    def test_ressource_planifiee_masquee_dans_la_liste_etudiant(self):
        planifiee = self._deposer(disponible_a_partir_de=self._futur()).data["id"]
        publiee = self._deposer(titre="Chapitre publié").data["id"]

        self.client.force_authenticate(self.etudiant)
        liste = self.client.get("/api/resources/", {"module": self.module.pk})
        self.assertEqual(liste.status_code, 200)
        self.assertEqual([item["id"] for item in liste.data], [publiee])
        self.assertNotIn(planifiee, [item["id"] for item in liste.data])

    def test_enseignant_voit_les_ressources_planifiees(self):
        planifiee = self._deposer(disponible_a_partir_de=self._futur()).data["id"]

        liste = self.client.get("/api/resources/", {"module": self.module.pk})
        self.assertEqual([item["id"] for item in liste.data], [planifiee])
        self.assertIs(liste.data[0]["est_publie"], False)

        detail = self.client.get(f"/api/resources/{planifiee}/")
        self.assertEqual(detail.status_code, 200)
        self.assertIs(detail.data["est_publie"], False)
        self.assertEqual(self.client.get(f"/api/resources/{planifiee}/versions/").status_code, 200)
        self.assertEqual(
            self.client.get(
                f"/api/resources/{planifiee}/versions/1/download/"
            ).status_code,
            200,
        )

    def test_etudiant_inscrit_refuse_avant_la_date(self):
        planifiee = self._deposer(disponible_a_partir_de=self._futur()).data["id"]
        self.client.force_authenticate(self.etudiant)

        detail = self.client.get(f"/api/resources/{planifiee}/")
        self.assertEqual(detail.status_code, 403)
        self.assertEqual(str(detail.data["detail"]), self.MESSAGE)

        versions = self.client.get(f"/api/resources/{planifiee}/versions/")
        self.assertEqual(versions.status_code, 403)
        self.assertEqual(str(versions.data["detail"]), self.MESSAGE)

        telechargement = self.client.get(
            f"/api/resources/{planifiee}/versions/1/download/"
        )
        self.assertEqual(telechargement.status_code, 403)
        self.assertEqual(str(telechargement.data["detail"]), self.MESSAGE)

    def test_etudiant_non_inscrit_reste_refuse_avant_la_date(self):
        planifiee = self._deposer(disponible_a_partir_de=self._futur()).data["id"]
        self.client.force_authenticate(self.etudiant_non_inscrit)

        detail = self.client.get(f"/api/resources/{planifiee}/")
        self.assertEqual(detail.status_code, 403)
        self.assertNotEqual(str(detail.data["detail"]), self.MESSAGE)

    def test_ressource_devient_visible_une_fois_la_date_passee(self):
        planifiee = self._deposer(disponible_a_partir_de=self._futur()).data["id"]
        Resource.objects.filter(pk=planifiee).update(
            disponible_a_partir_de=timezone.now() - timedelta(minutes=1)
        )

        self.client.force_authenticate(self.etudiant)
        liste = self.client.get("/api/resources/", {"module": self.module.pk})
        self.assertEqual([item["id"] for item in liste.data], [planifiee])
        self.assertIs(liste.data[0]["est_publie"], True)

        detail = self.client.get(f"/api/resources/{planifiee}/")
        self.assertEqual(detail.status_code, 200)
        self.assertEqual(self.client.get(f"/api/resources/{planifiee}/versions/").status_code, 200)
        self.assertEqual(
            self.client.get(
                f"/api/resources/{planifiee}/versions/1/download/"
            ).status_code,
            200,
        )

    def test_date_passee_a_la_creation_est_immediatement_visible(self):
        date = (timezone.now() - timedelta(hours=1)).isoformat()
        depot = self._deposer(disponible_a_partir_de=date)
        self.assertEqual(depot.status_code, 201, depot.data)
        self.assertIs(depot.data["est_publie"], True)

        self.client.force_authenticate(self.etudiant)
        liste = self.client.get("/api/resources/", {"module": self.module.pk})
        self.assertEqual([item["id"] for item in liste.data], [depot.data["id"]])


@override_settings(MEDIA_ROOT=MEDIA_TEST)
class SuppressionRessourceTests(APITestCase):
    """Suppression : déposant (A2) ou staff uniquement, 403 pour les autres."""

    @classmethod
    def setUpTestData(cls):
        cls.enseignant = User.objects.create_user("prof", password="motdepasse")
        UserRole.objects.create(user=cls.enseignant, role=Role.ENSEIGNANT)

        cls.autre_enseignant = User.objects.create_user("prof2", password="motdepasse")
        UserRole.objects.create(user=cls.autre_enseignant, role=Role.ENSEIGNANT)

        cls.staff = User.objects.create_user(
            "admin", password="motdepasse", is_staff=True
        )

        cls.etudiant = User.objects.create_user("lina", password="motdepasse")
        UserRole.objects.create(user=cls.etudiant, role=Role.ETUDIANT)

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
        return self.client.post(
            "/api/resources/upload/",
            {
                "titre": titre,
                "module": self.module.pk,
                "categorie": self.categorie.pk,
                "fichier": fichier("cours.pdf"),
            },
            format="multipart",
        )

    def _url(self, resource_id):
        return f"/api/resources/{resource_id}/"

    def test_enseignant_proprietaire_supprime_sa_ressource(self):
        resource_id = self._deposer().data["id"]

        reponse = self.client.delete(self._url(resource_id))
        self.assertEqual(reponse.status_code, 204, getattr(reponse, "data", None))
        self.assertFalse(Resource.objects.filter(pk=resource_id).exists())

    def test_staff_peut_supprimer_une_ressource(self):
        resource_id = self._deposer().data["id"]
        self.client.force_authenticate(self.staff)

        reponse = self.client.delete(self._url(resource_id))
        self.assertEqual(reponse.status_code, 204, getattr(reponse, "data", None))
        self.assertFalse(Resource.objects.filter(pk=resource_id).exists())

    def test_etudiant_inscrit_ne_peut_pas_supprimer(self):
        resource_id = self._deposer().data["id"]
        self.client.force_authenticate(self.etudiant)

        reponse = self.client.delete(self._url(resource_id))
        self.assertEqual(reponse.status_code, 403)
        self.assertTrue(Resource.objects.filter(pk=resource_id).exists())

    def test_enseignant_non_proprietaire_ne_peut_pas_supprimer(self):
        resource_id = self._deposer().data["id"]
        self.client.force_authenticate(self.autre_enseignant)

        reponse = self.client.delete(self._url(resource_id))
        self.assertEqual(reponse.status_code, 403)
        self.assertTrue(Resource.objects.filter(pk=resource_id).exists())

    def test_visiteur_anonyme_refuse(self):
        resource_id = self._deposer().data["id"]
        self.client.force_authenticate(None)

        reponse = self.client.delete(self._url(resource_id))
        self.assertIn(reponse.status_code, (401, 403))
        self.assertTrue(Resource.objects.filter(pk=resource_id).exists())

    def test_ressource_inexistante_retourne_404(self):
        reponse = self.client.delete(self._url(9999))
        self.assertEqual(reponse.status_code, 404)

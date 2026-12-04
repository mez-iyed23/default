from django.contrib.auth.models import User
from django.db import connection
from django.test.utils import CaptureQueriesContext
from rest_framework.test import APITestCase

from access_control.models import Enrollment, ModuleGroup, Role, UserRole
from organization.models import Module, Niveau, Specialite

from .models import ForumMessage, ForumThread


class ForumModuleTests(APITestCase):
    """R-06 : forum par module, protégé par les règles R-03."""

    @classmethod
    def setUpTestData(cls):
        cls.enseignant = User.objects.create_user("prof", password="motdepasse")
        UserRole.objects.create(user=cls.enseignant, role=Role.ENSEIGNANT)

        cls.etudiant_inscrit = User.objects.create_user("lina", password="motdepasse")
        cls.autre_inscrit = User.objects.create_user("omar", password="motdepasse")
        cls.etudiant_non_inscrit = User.objects.create_user("sami", password="motdepasse")
        for etudiant in (cls.etudiant_inscrit, cls.autre_inscrit, cls.etudiant_non_inscrit):
            UserRole.objects.create(user=etudiant, role=Role.ETUDIANT)

        specialite = Specialite.objects.create(code="GL", nom="Génie logiciel")
        niveau = Niveau.objects.create(specialite=specialite, code="L3", nom="Licence 3")
        cls.module = Module.objects.create(
            niveau=niveau, code="GL301", nom="Architecture logicielle"
        )
        groupe = ModuleGroup.objects.create(module=cls.module, nom="Groupe 1")
        Enrollment.objects.create(etudiant=cls.etudiant_inscrit, groupe=groupe)
        Enrollment.objects.create(etudiant=cls.autre_inscrit, groupe=groupe)

        cls.url_fils = f"/api/v1/modules/{cls.module.pk}/forum/"

    def _creer_fil(self, auteur=None, titre="Comment réviser ?"):
        self.client.force_authenticate(auteur or self.etudiant_inscrit)
        return self.client.post(
            self.url_fils,
            {"titre": titre, "contenu": "Quelle est la méthode conseillée ?"},
            format="json",
        )

    def _url_reponses(self, thread_id):
        return f"/api/v1/forum/threads/{thread_id}/reponses/"

    def _url_resolu(self, thread_id):
        return f"/api/v1/forum/threads/{thread_id}/resolu/"

    def test_etudiant_inscrit_cree_une_question(self):
        response = self._creer_fil()
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data["titre"], "Comment réviser ?")
        self.assertEqual(response.data["auteur_nom"], "lina")
        self.assertEqual(response.data["auteur_role"], "A1")
        self.assertFalse(response.data["est_resolu"])
        self.assertEqual(response.data["reponses"], [])
        self.assertIsNotNone(response.data["created_at"])
        self.assertEqual(ForumThread.objects.count(), 1)

    def test_enseignant_peut_aussi_creer_un_fil(self):
        response = self._creer_fil(self.enseignant, titre="Annonce")
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data["auteur_role"], "A2")

    def test_liste_triee_du_plus_recent_au_plus_ancien(self):
        self._creer_fil(titre="Première question")
        self._creer_fil(titre="Seconde question")

        self.client.force_authenticate(self.etudiant_inscrit)
        response = self.client.get(self.url_fils)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            [fil["titre"] for fil in response.data],
            ["Seconde question", "Première question"],
        )

    def test_enseignant_repond_et_reponse_est_marquee_enseignant(self):
        thread_id = self._creer_fil().data["id"]

        self.client.force_authenticate(self.enseignant)
        response = self.client.post(
            self._url_reponses(thread_id),
            {"contenu": "Travaillez les annales."},
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.data)
        self.assertTrue(response.data["est_reponse_enseignant"])
        self.assertEqual(response.data["auteur_role"], "A2")
        self.assertEqual(response.data["auteur_nom"], "prof")

    def test_reponse_etudiante_n_est_pas_marquee_enseignant(self):
        thread_id = self._creer_fil().data["id"]

        self.client.force_authenticate(self.autre_inscrit)
        response = self.client.post(
            self._url_reponses(thread_id),
            {"contenu": "Je confirme, les annales aident."},
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.data)
        self.assertFalse(response.data["est_reponse_enseignant"])
        self.assertEqual(response.data["auteur_role"], "A1")

    def test_detail_du_fil_contient_les_reponses(self):
        thread_id = self._creer_fil().data["id"]
        self.client.force_authenticate(self.enseignant)
        self.client.post(
            self._url_reponses(thread_id), {"contenu": "Réponse du prof."}, format="json"
        )

        self.client.force_authenticate(self.etudiant_inscrit)
        response = self.client.get(self._url_reponses(thread_id))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["id"], thread_id)
        self.assertEqual(len(response.data["reponses"]), 1)
        self.assertTrue(response.data["reponses"][0]["est_reponse_enseignant"])

    def test_auteur_marque_le_fil_comme_resolu(self):
        thread_id = self._creer_fil().data["id"]

        self.client.force_authenticate(self.etudiant_inscrit)
        response = self.client.patch(self._url_resolu(thread_id), {}, format="json")
        self.assertEqual(response.status_code, 200, response.data)
        self.assertTrue(response.data["est_resolu"])
        self.assertTrue(ForumThread.objects.get(pk=thread_id).est_resolu)

    def test_enseignant_marque_un_fil_comme_resolu(self):
        thread_id = self._creer_fil().data["id"]

        self.client.force_authenticate(self.enseignant)
        response = self.client.patch(
            self._url_resolu(thread_id), {"est_resolu": True}, format="json"
        )
        self.assertEqual(response.status_code, 200, response.data)
        self.assertTrue(response.data["est_resolu"])

    def test_etudiant_non_auteur_ne_peut_pas_marquer_resolu(self):
        thread_id = self._creer_fil().data["id"]

        self.client.force_authenticate(self.autre_inscrit)
        response = self.client.patch(self._url_resolu(thread_id), {}, format="json")
        self.assertEqual(response.status_code, 403)
        self.assertFalse(ForumThread.objects.get(pk=thread_id).est_resolu)

    def test_etudiant_non_inscrit_recoit_403_partout(self):
        thread_id = self._creer_fil().data["id"]
        self.client.force_authenticate(self.etudiant_non_inscrit)

        self.assertEqual(self.client.get(self.url_fils).status_code, 403)
        self.assertEqual(self._creer_fil(self.etudiant_non_inscrit).status_code, 403)
        self.assertEqual(self.client.get(self._url_reponses(thread_id)).status_code, 403)
        self.assertEqual(
            self.client.post(
                self._url_reponses(thread_id), {"contenu": "Intrusion"}, format="json"
            ).status_code,
            403,
        )
        self.assertEqual(
            self.client.patch(self._url_resolu(thread_id), {}, format="json").status_code,
            403,
        )
        self.assertEqual(ForumThread.objects.count(), 1)
        self.assertEqual(ForumMessage.objects.count(), 0)

    def test_visiteur_anonyme_refuse(self):
        self.client.force_authenticate(None)
        self.assertIn(self.client.get(self.url_fils).status_code, (401, 403))

    def test_question_sans_contenu_refusee(self):
        self.client.force_authenticate(self.etudiant_inscrit)
        response = self.client.post(self.url_fils, {"titre": "Sans corps"}, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(ForumThread.objects.count(), 0)

    def test_module_inexistant_retourne_404(self):
        self.client.force_authenticate(self.etudiant_inscrit)
        self.assertEqual(self.client.get("/api/v1/modules/9999/forum/").status_code, 404)

    def test_liste_garde_un_nombre_de_requetes_constant(self):
        # Un fil de départ : la mesure de référence n'est pas une liste vide,
        # cas où Django n'exécute aucun préchargement.
        premier = self._creer_fil(titre="Question de départ")
        self.assertEqual(premier.status_code, 201, premier.data)
        self.client.force_authenticate(self.enseignant)
        self.client.post(
            self._url_reponses(premier.data["id"]), {"contenu": "Réponse."}, format="json"
        )

        def compter_requetes():
            self.client.force_authenticate(self.etudiant_inscrit)
            with CaptureQueriesContext(connection) as contexte:
                reponse = self.client.get(self.url_fils)
            self.assertEqual(reponse.status_code, 200)
            return len(contexte.captured_queries), len(reponse.data)

        depart, nombre_depart = compter_requetes()

        for titre in ("Deuxième question", "Troisième question"):
            fil = self._creer_fil(titre=titre)
            self.assertEqual(fil.status_code, 201, fil.data)
            self.client.force_authenticate(self.enseignant)
            reponse = self.client.post(
                self._url_reponses(fil.data["id"]), {"contenu": "Réponse."}, format="json"
            )
            self.assertEqual(reponse.status_code, 201, reponse.data)

        arrivee, nombre_arrivee = compter_requetes()
        self.assertEqual(nombre_arrivee, nombre_depart + 2)
        self.assertEqual(arrivee, depart)

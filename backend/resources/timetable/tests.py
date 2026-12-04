"""Tests du module M1 — emploi du temps (E-02 à E-06, RBAC, R13)."""

from datetime import date, timedelta

from django.contrib.auth.models import User
from django.utils import timezone
from rest_framework.test import APITestCase

from access_control.models import Enrollment, ModuleGroup, Role, UserRole
from organization.models import Module, Niveau, Specialite

from .models import (
    Creneau,
    DemandeModification,
    Notification,
    Salle,
    Seance,
    Semestre,
    StatutSalle,
    StatutSeance,
    TypeDemande,
    TypeSeance,
)


def creer_utilisateur(identifiant, role=None):
    user = User.objects.create_user(identifiant, password="motdepasse")
    if role:
        UserRole.objects.create(user=user, role=role)
    return user


class EmploiDuTempsTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.n1 = creer_utilisateur("n1", Role.N1)
        cls.n2 = creer_utilisateur("n2", Role.N2)
        cls.a3 = creer_utilisateur("a3", Role.A3)
        cls.enseignant = creer_utilisateur("enseignant", Role.ENSEIGNANT)
        cls.enseignant2 = creer_utilisateur("enseignant2", Role.ENSEIGNANT)
        cls.etudiant = creer_utilisateur("etudiant", Role.ETUDIANT)
        cls.etudiant_autre_groupe = creer_utilisateur("etudiant2", Role.ETUDIANT)

        cls.semestre = Semestre.objects.create(
            code="S1",
            libelle="Semestre 1",
            annee_universitaire="2026/2027",
            date_debut=timezone.localdate() - timedelta(days=30),
            date_fin=timezone.localdate() + timedelta(days=90),
        )
        cls.creneau = Creneau.objects.create(
            ordre=1, heure_debut="08:30", heure_fin="10:00"
        )
        cls.creneau2 = Creneau.objects.create(
            ordre=2, heure_debut="10:15", heure_fin="11:45"
        )

        specialite = Specialite.objects.create(code="GL", nom="Génie logiciel")
        niveau = Niveau.objects.create(specialite=specialite, code="L3", nom="Licence 3")
        cls.module = Module.objects.create(niveau=niveau, code="GL301", nom="Architecture")
        cls.module2 = Module.objects.create(niveau=niveau, code="GL302", nom="Bases de données")

        cls.groupe1 = ModuleGroup.objects.create(module=cls.module, nom="Groupe 1")
        cls.groupe2 = ModuleGroup.objects.create(module=cls.module, nom="Groupe 2")
        Enrollment.objects.create(etudiant=cls.etudiant, groupe=cls.groupe1)
        Enrollment.objects.create(etudiant=cls.etudiant_autre_groupe, groupe=cls.groupe2)

        cls.salle = Salle.objects.create(code="S-101", capacite=40)
        cls.salle2 = Salle.objects.create(code="S-102", capacite=40)
        cls.salle_maintenance = Salle.objects.create(
            code="S-303", capacite=30, statut=StatutSalle.MAINTENANCE
        )

    # ------------------------------------------------------------------ #
    # Aides                                                              #
    # ------------------------------------------------------------------ #

    def _corps(self, **surcharge):
        corps = {
            "semestre": self.semestre.pk,
            "module": self.module.pk,
            "type": TypeSeance.TD,
            "groupe": self.groupe1.pk,
            "enseignant": self.enseignant.pk,
            "salle": self.salle.pk,
            "jour": 0,
            "creneau": self.creneau.pk,
        }
        corps.update(surcharge)
        return corps

    def _creer_seance(self, **surcharge):
        return Seance.objects.create(
            semestre=self.semestre,
            module=self.module,
            type=TypeSeance.TD,
            groupe=surcharge.get("groupe", self.groupe1),
            enseignant=surcharge.get("enseignant", self.enseignant),
            salle=surcharge.get("salle", self.salle),
            jour=surcharge.get("jour", 0),
            creneau=surcharge.get("creneau", self.creneau),
            date_ponctuelle=surcharge.get("date_ponctuelle"),
        )

    # ------------------------------------------------------------------ #
    # E-01 / E-02 — création et conflits                                 #
    # ------------------------------------------------------------------ #

    def test_creation_valide(self):
        self.client.force_authenticate(self.n1)
        response = self.client.post("/api/v1/seances/", self._corps(), format="json")
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(Seance.objects.count(), 1)

    def test_conflit_enseignant_refuse(self):
        self._creer_seance(salle=self.salle2)
        self.client.force_authenticate(self.n1)
        response = self.client.post(
            "/api/v1/seances/", self._corps(salle=self.salle.pk, groupe=self.groupe2.pk),
            format="json",
        )
        self.assertEqual(response.status_code, 409, response.data)
        self.assertEqual(response.data["conflits"][0]["ressource"], "enseignant")
        self.assertEqual(Seance.objects.count(), 1)

    def test_conflit_salle_refuse(self):
        self._creer_seance(enseignant=self.enseignant2)
        self.client.force_authenticate(self.n1)
        response = self.client.post(
            "/api/v1/seances/", self._corps(groupe=self.groupe2.pk), format="json"
        )
        self.assertEqual(response.status_code, 409, response.data)
        self.assertEqual(response.data["conflits"][0]["ressource"], "salle")

    def test_conflit_groupe_refuse(self):
        self._creer_seance(enseignant=self.enseignant2, salle=self.salle2)
        self.client.force_authenticate(self.n1)
        response = self.client.post("/api/v1/seances/", self._corps(), format="json")
        self.assertEqual(response.status_code, 409, response.data)
        self.assertEqual(response.data["conflits"][0]["ressource"], "groupe")

    def test_salle_en_maintenance_refusee(self):
        self.client.force_authenticate(self.n1)
        response = self.client.post(
            "/api/v1/seances/", self._corps(salle=self.salle_maintenance.pk), format="json"
        )
        self.assertEqual(response.status_code, 409, response.data)
        self.assertIn("maintenance", response.data["detail"].lower())
        self.assertEqual(Seance.objects.count(), 0)

    def test_mock_r13_refuse_la_salle_en_maintenance(self):
        response = self.client.get("/api/v1/mock/r13/salles/S-303/disponibilite/")
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.data["disponible"])

        response = self.client.get("/api/v1/mock/r13/salles/S-101/disponibilite/")
        self.assertTrue(response.data["disponible"])

    # ------------------------------------------------------------------ #
    # RBAC                                                               #
    # ------------------------------------------------------------------ #

    def test_etudiant_ne_peut_pas_creer(self):
        self.client.force_authenticate(self.etudiant)
        self.assertEqual(
            self.client.post("/api/v1/seances/", self._corps(), format="json").status_code, 403
        )

    def test_a3_lecture_seule(self):
        self._creer_seance()
        self.client.force_authenticate(self.a3)
        self.assertEqual(self.client.get("/api/v1/seances/").status_code, 200)
        self.assertEqual(
            self.client.post("/api/v1/seances/", self._corps(), format="json").status_code, 403
        )

    def test_visiteur_anonyme_refuse(self):
        response = self.client.get("/api/v1/seances/")
        self.assertIn(response.status_code, (401, 403))

    def test_etudiant_voit_uniquement_son_groupe(self):
        seance_groupe1 = self._creer_seance()
        seance_groupe2 = self._creer_seance(
            groupe=self.groupe2, enseignant=self.enseignant2, salle=self.salle2
        )
        self.client.force_authenticate(self.etudiant)
        response = self.client.get("/api/v1/seances/")
        self.assertEqual(response.status_code, 200)
        identifiants = {seance["id"] for seance in response.data}
        self.assertEqual(identifiants, {seance_groupe1.pk})
        self.assertNotIn(seance_groupe2.pk, identifiants)

    def test_enseignant_voit_uniquement_ses_seances(self):
        sienne = self._creer_seance()
        autre = self._creer_seance(
            groupe=self.groupe2, enseignant=self.enseignant2, salle=self.salle2
        )
        self.client.force_authenticate(self.enseignant)
        identifiants = {seance["id"] for seance in self.client.get("/api/v1/seances/").data}
        self.assertEqual(identifiants, {sienne.pk})
        self.assertNotIn(autre.pk, identifiants)

    def test_n2_voit_tout(self):
        self._creer_seance()
        self._creer_seance(groupe=self.groupe2, enseignant=self.enseignant2, salle=self.salle2)
        self.client.force_authenticate(self.n2)
        self.assertEqual(len(self.client.get("/api/v1/seances/").data), 2)

    # ------------------------------------------------------------------ #
    # E-05 / E-06 — vues, validation, publication, verrouillage          #
    # ------------------------------------------------------------------ #

    def test_vue_semaine_filtre_les_seances(self):
        self._creer_seance(jour=0)
        self._creer_seance(
            groupe=self.groupe2, enseignant=self.enseignant2, salle=self.salle2, jour=5
        )
        self.client.force_authenticate(self.n1)
        lundi = timezone.localdate() - timedelta(days=timezone.localdate().weekday())
        response = self.client.get("/api/v1/seances/", {"semaine": lundi.isoformat()})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 2)
        self.assertEqual(response.data[0]["dates_occurrence"], [lundi.isoformat()])

    def test_publication_sans_validation_refusee(self):
        self._creer_seance()
        self.client.force_authenticate(self.n1)
        response = self.client.post("/api/v1/emploi-du-temps/publier/", {}, format="json")
        self.assertEqual(response.status_code, 400, response.data)

    def test_validation_et_publication_verrouillent(self):
        seance = self._creer_seance()
        self.client.force_authenticate(self.n1)

        self.assertEqual(
            self.client.post("/api/v1/emploi-du-temps/valider/", {}, format="json").status_code,
            200,
        )
        response = self.client.post("/api/v1/emploi-du-temps/publier/", {}, format="json")
        self.assertEqual(response.status_code, 200, response.data)
        self.assertTrue(response.data["verrouille"])

        seance.refresh_from_db()
        self.assertEqual(seance.statut, StatutSeance.PUBLIEE)
        self.assertTrue(
            Notification.objects.filter(utilisateur=self.etudiant).exists(),
            "l'étudiant du groupe doit être notifié",
        )
        self.assertTrue(Notification.objects.filter(utilisateur=self.enseignant).exists())

        # Toute modification est bloquée après publication (E-06).
        response = self.client.patch(
            f"/api/v1/seances/{seance.pk}/", {"salle": self.salle2.pk}, format="json"
        )
        self.assertEqual(response.status_code, 423, response.data)
        self.assertEqual(
            self.client.post("/api/v1/seances/", self._corps(jour=1), format="json").status_code,
            423,
        )

    def test_validation_refusee_si_conflit(self):
        seance = self._creer_seance()
        Seance.objects.create(
            semestre=self.semestre,
            module=self.module,
            type=TypeSeance.CM,
            groupe=None,
            enseignant=seance.enseignant,
            salle=self.salle2,
            jour=0,
            creneau=self.creneau2,
        )
        # Conflit créé à la main (contournement de l'API) : la validation le détecte.
        seance.creneau = self.creneau2
        seance.save()
        self.client.force_authenticate(self.n1)
        response = self.client.post("/api/v1/emploi-du-temps/valider/", {}, format="json")
        self.assertEqual(response.status_code, 409, response.data)
        self.assertTrue(response.data["conflits"])

    def test_modification_avant_publication_est_controlee(self):
        seance = self._creer_seance()
        self._creer_seance(
            groupe=self.groupe2, enseignant=self.enseignant2, salle=self.salle2
        )
        self.client.force_authenticate(self.n1)
        response = self.client.patch(
            f"/api/v1/seances/{seance.pk}/", {"salle": self.salle2.pk}, format="json"
        )
        self.assertEqual(response.status_code, 409, response.data)

    # ------------------------------------------------------------------ #
    # Demandes de modification et rattrapage                             #
    # ------------------------------------------------------------------ #

    def test_demande_rattrapage_acceptee_cree_une_seance(self):
        seance = self._creer_seance()
        self.client.force_authenticate(self.enseignant)
        response = self.client.post(
            "/api/v1/demandes/",
            {
                "seance": seance.pk,
                "type": TypeDemande.ABSENCE,
                "motif": "Mission de recherche",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.data)
        demande_id = response.data["id"]

        # Un autre enseignant ne peut pas déposer pour cette séance.
        self.client.force_authenticate(self.enseignant2)
        self.assertEqual(
            self.client.post(
                "/api/v1/demandes/",
                {"seance": seance.pk, "type": TypeDemande.ABSENCE, "motif": "Test"},
                format="json",
            ).status_code,
            403,
        )

        date_rattrapage = timezone.localdate() + timedelta(days=3)
        self.client.force_authenticate(self.n1)
        response = self.client.post(
            f"/api/v1/demandes/{demande_id}/decision/",
            {
                "decision": "ACCEPTER",
                "date_proposee": date_rattrapage.isoformat(),
                "creneau_propose": self.creneau2.pk,
                "commentaire": "Rattrapage validé",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 200, response.data)
        demande = DemandeModification.objects.get(pk=demande_id)
        self.assertIsNotNone(demande.seance_creee)
        self.assertEqual(demande.seance_creee.statut, StatutSeance.RATTRAPAGE)
        self.assertEqual(demande.seance_creee.date_ponctuelle, date_rattrapage)

    def test_demande_rattrapage_en_conflit_refusee(self):
        _ = self._creer_seance()
        date_rattrapage = timezone.localdate() + timedelta(days=3)
        # Une séance occupe déjà la salle et le créneau proposés ce jour-là.
        Seance.objects.create(
            semestre=self.semestre,
            module=self.module,
            type=TypeSeance.TD,
            groupe=self.groupe2,
            enseignant=self.enseignant2,
            salle=self.salle2,
            jour=date_rattrapage.weekday(),
            creneau=self.creneau2,
            date_ponctuelle=date_rattrapage,
        )
        seance = Seance.objects.first()
        demande = DemandeModification.objects.create(
            seance=seance,
            demandeur=self.enseignant,
            type=TypeDemande.RATTRAPAGE,
            motif="Report",
            date_proposee=date_rattrapage,
            creneau_propose=self.creneau2,
            salle_proposee=self.salle2,
        )
        self.client.force_authenticate(self.n1)
        response = self.client.post(
            f"/api/v1/demandes/{demande.pk}/decision/",
            {"decision": "ACCEPTER"},
            format="json",
        )
        self.assertEqual(response.status_code, 409, response.data)
        demande.refresh_from_db()
        self.assertEqual(demande.statut, "EN_ATTENTE")

    # ------------------------------------------------------------------ #
    # Référentiels et état                                               #
    # ------------------------------------------------------------------ #

    def test_referentiels_et_etat(self):
        self._creer_seance()
        self.client.force_authenticate(self.n1)
        self.assertEqual(self.client.get("/api/v1/semestres/").status_code, 200)
        self.assertEqual(self.client.get("/api/v1/creneaux/").status_code, 200)
        self.assertEqual(self.client.get("/api/v1/salles/").status_code, 200)

        response = self.client.get("/api/v1/emploi-du-temps/")
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["statut"], "BROUILLON")
        self.assertEqual(response.data["nombre_seances"], 1)
        self.assertEqual(response.data["conflits"], [])

    def test_detail_seance_controle(self):
        seance = self._creer_seance()
        self.client.force_authenticate(self.etudiant_autre_groupe)
        self.assertEqual(self.client.get(f"/api/v1/seances/{seance.pk}/").status_code, 404)

    def test_journal_trace_les_validations(self):
        self._creer_seance()
        self.client.force_authenticate(self.n1)
        self.client.post("/api/v1/emploi-du-temps/valider/", {}, format="json")
        response = self.client.get("/api/v1/emploi-du-temps/journal/")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(any(action["action"] == "VALIDATION" for action in response.data))

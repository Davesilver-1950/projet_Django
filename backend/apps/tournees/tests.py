"""Tests API de création et de consultation des tournées."""

from datetime import date

from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from apps.accounts.models import RoleUtilisateur, Utilisateur
from apps.flotte.models import Colis, Livreur, TypeVehicule, Vehicule
from apps.reseau.models import PointRoutier, TronconRoutier
from apps.tournees.models import Tournee


class TourneesAPITests(APITestCase):
    def setUp(self):
        self.gestionnaire = Utilisateur.objects.create_user(
            username="gestionnaire_tournee",
            email="gestionnaire.tournee@test.cm",
            password="PasswordTest123!",
            role=RoleUtilisateur.GESTIONNAIRE,
        )
        livreur_user = Utilisateur.objects.create_user(
            username="livreur_tournee",
            email="livreur.tournee@test.cm",
            password="PasswordTest123!",
            role=RoleUtilisateur.LIVREUR,
        )
        self.livreur = Livreur.objects.create(
            utilisateur=livreur_user,
            nom="Livreur Test",
            telephone_fictif="690000001",
            disponible=True,
        )
        self.vehicule = Vehicule.objects.create(
            immatriculation_fictif="LT-001-CM",
            type_vehicule=TypeVehicule.MOTO,
            capacite_kg=10,
        )
        self.depart = PointRoutier.objects.create(
            nom="Départ Test", quartier="Akwa", repere="Repère départ"
        )
        self.arrivee = PointRoutier.objects.create(
            nom="Arrivée Test", quartier="Bonanjo", repere="Repère arrivée"
        )
        TronconRoutier.objects.create(
            origine=self.depart,
            destination=self.arrivee,
            distance_km=2,
            duree_base_min=5,
            double_sens=False,
        )
        self.colis = Colis.objects.create(
            reference="COLIS-TOURNEE-001",
            poids_kg=2,
            point_livraison=self._point_livraison(),
        )

    def _point_livraison(self):
        from apps.flotte.models import PointLivraison

        return PointLivraison.objects.create(
            destinataire_fictif="Destinataire Test",
            quartier="Bonanjo",
            repere="Face au marché fictif",
            point_routier=self.arrivee,
        )

    def _payload(self, **overrides):
        payload = {
            "date": date(2026, 12, 10).isoformat(),
            "livreur_id": self.livreur.id,
            "vehicule_id": self.vehicule.id,
            "points_ids": [self.depart.id, self.arrivee.id],
            "colis_ids": [self.colis.id],
            "critere": "distance",
        }
        payload.update(overrides)
        return payload

    def test_gestionnaire_cree_une_tournee_et_ses_etapes(self):
        self.client.force_authenticate(self.gestionnaire)

        response = self.client.post(
            reverse("tournees:tournee-create"), self._payload(), format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Tournee.objects.count(), 1)
        tournee = Tournee.objects.get()
        self.assertEqual(tournee.etapes.count(), 1)
        self.assertEqual(list(tournee.colis.values_list("id", flat=True)), [self.colis.id])
        self.assertEqual(response.data["distance_totale_km"], 2.0)

    def test_capacite_insuffisante_refuse_la_tournee(self):
        self.client.force_authenticate(self.gestionnaire)
        self.vehicule.capacite_kg = 1
        self.vehicule.save(update_fields=["capacite_kg"])

        response = self.client.post(
            reverse("tournees:tournee-create"), self._payload(), format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(Tournee.objects.count(), 0)

    def test_absence_de_chemin_ne_cree_pas_de_tournee(self):
        self.client.force_authenticate(self.gestionnaire)
        point_isole = PointRoutier.objects.create(
            nom="Point Isolé Tournée", quartier="Manoka", repere="Débarcadère"
        )

        response = self.client.post(
            reverse("tournees:tournee-create"),
            self._payload(points_ids=[self.depart.id, point_isole.id]),
            format="json",
        )

        self.assertEqual(response.status_code, 422)
        self.assertEqual(response.data["code"], "AUCUN_ITINERAIRE")
        self.assertEqual(Tournee.objects.count(), 0)

    def test_livreur_affecte_consulte_sa_tournee(self):
        self.client.force_authenticate(self.gestionnaire)
        creation = self.client.post(
            reverse("tournees:tournee-create"), self._payload(), format="json"
        )
        self.client.force_authenticate(self.livreur.utilisateur)

        response = self.client.get(
            reverse("tournees:tournee-detail", args=[creation.data["id"]])
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["livreur"], self.livreur.id)

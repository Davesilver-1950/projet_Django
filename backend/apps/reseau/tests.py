"""Tests du module réseau (Serena) : permissions, validation, T4 / T5 / T6 et scénarios."""

from io import StringIO

from django.core.management import call_command
from django.core.management.base import CommandError
from django.urls import reverse
from rest_framework.test import APITestCase

from apps.accounts.models import RoleUtilisateur, Utilisateur
from apps.reseau.models import PointRoutier, TronconRoutier

MOT_DE_PASSE = "MotDePasseFictif123"


def creer_compte(username, role):
    return Utilisateur.objects.create_user(
        username=username,
        email=f"{username}@exemple.fictif",
        password=MOT_DE_PASSE,
        role=role,
    )


class ReseauBaseTestCase(APITestCase):
    """Petit graphe fictif : A->D par B (5 km, court) ou par C (7 km, détour)."""

    def setUp(self):
        self.admin = creer_compte("admin1", RoleUtilisateur.ADMIN)
        self.gestionnaire = creer_compte("gest1", RoleUtilisateur.GESTIONNAIRE)
        self.livreur = creer_compte("liv1", RoleUtilisateur.LIVREUR)

        self.a = PointRoutier.objects.create(nom="Bonanjo", quartier="Bonanjo")
        self.b = PointRoutier.objects.create(nom="Akwa", quartier="Akwa")
        self.c = PointRoutier.objects.create(nom="Deido", quartier="Deido")
        self.d = PointRoutier.objects.create(nom="Bonamoussadi", quartier="Bonamoussadi")

        self.ab = self.troncon(self.a, self.b, 2.0, 6.0)
        self.bd = self.troncon(self.b, self.d, 3.0, 8.0)
        self.ac = self.troncon(self.a, self.c, 3.0, 7.0)
        self.cd = self.troncon(self.c, self.d, 4.0, 9.0)

        self.url_liste = reverse("reseau:troncon-list")

    @staticmethod
    def troncon(origine, destination, distance, duree, **extra):
        return TronconRoutier.objects.create(
            origine=origine,
            destination=destination,
            distance_km=distance,
            duree_base_min=duree,
            **extra,
        )

    def url_detail(self, troncon):
        return reverse("reseau:troncon-detail", args=[troncon.id])

    def url_action(self, troncon, nom):
        return reverse(f"reseau:troncon-{nom}", args=[troncon.id])

    def calculer(self, critere="distance", vehicule="vehicule_leger"):
        """Appelle le moteur de Yannis (POST /api/itineraires/calculer/) A -> D."""
        self.client.force_authenticate(self.gestionnaire)
        return self.client.post(
            reverse("itineraires:calculer-itineraire"),
            {
                "origine_id": self.a.id,
                "destination_id": self.d.id,
                "type_vehicule": vehicule,
                "critere": critere,
                "enregistrer": False,
            },
            format="json",
        )


class PermissionsReseauTests(ReseauBaseTestCase):
    def test_anonyme_refuse_401(self):
        r = self.client.get(self.url_liste)
        self.assertEqual(r.status_code, 401)
        self.assertEqual(r.json()["code"], "NON_AUTHENTIFIE")
        self.assertEqual(self.client.post(self.url_liste, {}, format="json").status_code, 401)

    def test_livreur_peut_lire_mais_pas_ecrire(self):
        self.client.force_authenticate(self.livreur)
        self.assertEqual(self.client.get(self.url_liste).status_code, 200)

        r = self.client.post(
            self.url_liste,
            {"origine": self.a.id, "destination": self.b.id, "distance_km": 1, "duree_base_min": 1},
            format="json",
        )
        self.assertEqual(r.status_code, 403)
        self.assertEqual(r.json()["code"], "ACCES_INTERDIT")

        self.assertEqual(self.client.post(self.url_action(self.ab, "fermer")).status_code, 403)
        self.assertEqual(self.client.delete(self.url_detail(self.ab)).status_code, 403)
        self.ab.refresh_from_db()
        self.assertFalse(self.ab.est_ferme)

    def test_gestionnaire_et_admin_peuvent_creer_un_troncon(self):
        autre = PointRoutier.objects.create(nom="Logbaba", quartier="Logbaba")
        for utilisateur in (self.gestionnaire, self.admin):
            self.client.force_authenticate(utilisateur)
            r = self.client.post(
                self.url_liste,
                {
                    "origine": self.d.id,
                    "destination": autre.id,
                    "distance_km": 6.5,
                    "duree_base_min": 14,
                },
                format="json",
            )
            self.assertEqual(r.status_code, 201, r.content)
            self.assertEqual(r.json()["libelle"], "Bonamoussadi <-> Logbaba")
            TronconRoutier.objects.filter(pk=r.json()["id"]).delete()


class ValidationTronconsTests(ReseauBaseTestCase):
    """T5 : poids négatif refusé (et autres entrées invalides)."""

    def setUp(self):
        super().setUp()
        self.client.force_authenticate(self.gestionnaire)
        self.autre = PointRoutier.objects.create(nom="Logbaba", quartier="Logbaba")

    def payload(self, **surcharge):
        data = {
            "origine": self.d.id,
            "destination": self.autre.id,
            "distance_km": 5.0,
            "duree_base_min": 10.0,
        }
        data.update(surcharge)
        return data

    def test_t5_distance_negative_refusee(self):
        avant = TronconRoutier.objects.count()
        r = self.client.post(self.url_liste, self.payload(distance_km=-3), format="json")
        self.assertEqual(r.status_code, 400)
        self.assertEqual(r.json()["code"], "DONNEES_INVALIDES")
        self.assertIn("distance_km", r.json()["details"])
        self.assertEqual(TronconRoutier.objects.count(), avant)

    def test_t5_duree_negative_ou_nulle_refusee(self):
        for valeur in (-1, 0):
            r = self.client.post(self.url_liste, self.payload(duree_base_min=valeur), format="json")
            self.assertEqual(r.status_code, 400)
            self.assertIn("duree_base_min", r.json()["details"])

    def test_distance_nan_refusee(self):
        r = self.client.post(self.url_liste, self.payload(distance_km="nan"), format="json")
        self.assertEqual(r.status_code, 400)

    def test_modification_vers_poids_negatif_refusee(self):
        r = self.client.patch(self.url_detail(self.ab), {"distance_km": -1}, format="json")
        self.assertEqual(r.status_code, 400)
        self.ab.refresh_from_db()
        self.assertEqual(self.ab.distance_km, 2.0)

    def test_origine_egale_destination_refusee(self):
        r = self.client.post(
            self.url_liste, self.payload(origine=self.d.id, destination=self.d.id), format="json"
        )
        self.assertEqual(r.status_code, 400)
        self.assertIn("destination", r.json()["details"])

    def test_doublon_de_troncon_refuse(self):
        r = self.client.post(
            self.url_liste, self.payload(origine=self.a.id, destination=self.b.id), format="json"
        )
        self.assertEqual(r.status_code, 400)

    def test_nom_de_point_unique(self):
        r = self.client.post(
            reverse("reseau:point-list"), {"nom": "Bonanjo", "quartier": "Bonanjo"}, format="json"
        )
        self.assertEqual(r.status_code, 400)

    def test_troncon_inexistant_404_json(self):
        r = self.client.get(reverse("reseau:troncon-detail", args=[999999]))
        self.assertEqual(r.status_code, 404)
        self.assertEqual(r.json()["code"], "RESSOURCE_INTROUVABLE")


class FermetureEtCalculTests(ReseauBaseTestCase):
    """T4 (tronçon fermé exclu) et T6 (modifier un tronçon change le résultat)."""

    def test_t4_troncon_ferme_exclu_du_calcul(self):
        avant = self.calculer().json()
        self.assertEqual(avant["noeuds_traverses_noms"], ["Bonanjo", "Akwa", "Bonamoussadi"])
        self.assertAlmostEqual(avant["distance_totale_km"], 5.0)

        self.client.force_authenticate(self.gestionnaire)
        r = self.client.post(self.url_action(self.ab, "fermer"))
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.json()["est_ferme"])
        self.assertEqual(r.json()["praticable_pour"], {"moto": False, "vehicule_leger": False})

        apres = self.calculer().json()
        self.assertEqual(apres["noeuds_traverses_noms"], ["Bonanjo", "Deido", "Bonamoussadi"])
        self.assertAlmostEqual(apres["distance_totale_km"], 7.0)
        self.assertNotIn(self.ab.id, [e["troncon_id"] for e in apres["etapes"]])

    def test_rouvrir_retablit_le_chemin_court(self):
        self.client.force_authenticate(self.gestionnaire)
        self.client.post(self.url_action(self.ab, "fermer"))
        r = self.client.post(self.url_action(self.ab, "rouvrir"))
        self.assertEqual(r.status_code, 200)
        self.assertFalse(r.json()["est_ferme"])
        self.assertAlmostEqual(self.calculer().json()["distance_totale_km"], 5.0)

    def test_double_fermeture_et_double_reouverture_409(self):
        self.client.force_authenticate(self.gestionnaire)
        self.assertEqual(self.client.post(self.url_action(self.ab, "fermer")).status_code, 200)
        r = self.client.post(self.url_action(self.ab, "fermer"))
        self.assertEqual(r.status_code, 409)
        self.assertEqual(r.json()["code"], "TRONCON_DEJA_FERME")

        r = self.client.post(self.url_action(self.cd, "rouvrir"))
        self.assertEqual(r.status_code, 409)
        self.assertEqual(r.json()["code"], "TRONCON_DEJA_OUVERT")

    def test_aucun_chemin_apres_fermetures_422_explicite(self):
        self.client.force_authenticate(self.gestionnaire)
        self.client.post(self.url_action(self.ab, "fermer"))
        self.client.post(self.url_action(self.ac, "fermer"))
        r = self.calculer()
        self.assertEqual(r.status_code, 422)
        self.assertEqual(r.json()["code"], "AUCUN_ITINERAIRE")

    def test_route_impraticable_exclue_comme_un_troncon_ferme(self):
        self.client.force_authenticate(self.gestionnaire)
        r = self.client.patch(self.url_detail(self.ab), {"etat_route": "impraticable"}, format="json")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(
            self.calculer().json()["noeuds_traverses_noms"], ["Bonanjo", "Deido", "Bonamoussadi"]
        )

    def test_praticabilite_par_type_de_vehicule(self):
        self.client.force_authenticate(self.gestionnaire)
        self.client.patch(self.url_detail(self.ab), {"praticable_vehicule_leger": False}, format="json")
        vl = self.calculer(vehicule="vehicule_leger").json()
        moto = self.calculer(vehicule="moto").json()
        self.assertEqual(vl["noeuds_traverses_noms"], ["Bonanjo", "Deido", "Bonamoussadi"])
        self.assertEqual(moto["noeuds_traverses_noms"], ["Bonanjo", "Akwa", "Bonamoussadi"])

    def test_t6_modifier_la_distance_change_le_resultat(self):
        self.assertAlmostEqual(self.calculer().json()["distance_totale_km"], 5.0)
        self.client.force_authenticate(self.gestionnaire)
        r = self.client.patch(self.url_detail(self.ab), {"distance_km": 10.0}, format="json")
        self.assertEqual(r.status_code, 200)
        apres = self.calculer().json()
        self.assertEqual(apres["noeuds_traverses_noms"], ["Bonanjo", "Deido", "Bonamoussadi"])
        self.assertAlmostEqual(apres["distance_totale_km"], 7.0)

    def test_t6_modifier_la_congestion_change_le_chemin_le_plus_rapide(self):
        avant = self.calculer(critere="temps").json()
        self.assertEqual(avant["noeuds_traverses_noms"], ["Bonanjo", "Akwa", "Bonamoussadi"])

        self.client.force_authenticate(self.gestionnaire)
        r = self.client.patch(self.url_detail(self.bd), {"congestion": "forte"}, format="json")
        self.assertEqual(r.status_code, 200)

        apres = self.calculer(critere="temps").json()
        self.assertEqual(apres["noeuds_traverses_noms"], ["Bonanjo", "Deido", "Bonamoussadi"])
        self.assertGreater(avant["distance_totale_km"], 0)

    def test_filtre_est_ferme(self):
        self.client.force_authenticate(self.gestionnaire)
        self.client.post(self.url_action(self.ab, "fermer"))
        r = self.client.get(self.url_liste, {"est_ferme": "true"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual([t["id"] for t in r.json()], [self.ab.id])
        self.assertEqual(self.client.get(self.url_liste, {"est_ferme": "peut-etre"}).status_code, 400)


class ScenariosReseauTests(APITestCase):
    """Commande charger_scenario_reseau : normal, congestion, route_fermee."""

    def setUp(self):
        self.gestionnaire = creer_compte("gest1", RoleUtilisateur.GESTIONNAIRE)
        self.client.force_authenticate(self.gestionnaire)

    @staticmethod
    def charger(nom):
        call_command("charger_scenario_reseau", nom, stdout=StringIO())

    def calculer(self, critere):
        ids = {p.nom: p.id for p in PointRoutier.objects.all()}
        r = self.client.post(
            reverse("itineraires:calculer-itineraire"),
            {
                "origine_id": ids["Bonanjo"],
                "destination_id": ids["Bonamoussadi"],
                "type_vehicule": "vehicule_leger",
                "critere": critere,
                "enregistrer": False,
            },
            format="json",
        )
        self.assertEqual(r.status_code, 200, r.content)
        return r.json()

    def test_taille_du_graphe_et_absence_de_fermeture_en_normal(self):
        self.charger("normal")
        self.assertGreaterEqual(PointRoutier.objects.count(), 10)
        self.assertGreaterEqual(TronconRoutier.objects.count(), 15)
        self.assertEqual(TronconRoutier.objects.filter(est_ferme=True).count(), 0)

    def test_scenario_normal_distance_8_6_km(self):
        self.charger("normal")
        res = self.calculer("distance")
        self.assertEqual(res["noeuds_traverses_noms"], ["Bonanjo", "Akwa", "Deido", "Bonamoussadi"])
        self.assertAlmostEqual(res["distance_totale_km"], 8.6)

    def test_scenario_congestion_le_plus_rapide_n_est_pas_le_plus_court(self):
        self.charger("congestion")
        court = self.calculer("distance")
        rapide = self.calculer("temps")
        self.assertAlmostEqual(court["distance_totale_km"], 8.6)
        self.assertAlmostEqual(rapide["distance_totale_km"], 10.8)
        self.assertLess(rapide["temps_total_min"], court["temps_total_min"])

    def test_scenario_route_fermee_allonge_le_trajet(self):
        self.charger("normal")
        avant = self.calculer("distance")
        self.charger("route_fermee")
        self.assertEqual(TronconRoutier.objects.filter(est_ferme=True).count(), 1)
        apres = self.calculer("distance")
        self.assertEqual(
            apres["noeuds_traverses_noms"],
            ["Bonanjo", "Akwa", "Deido", "Makepe", "Bonamoussadi"],
        )
        self.assertAlmostEqual(apres["distance_totale_km"] - avant["distance_totale_km"], 2.0)

    def test_retour_au_scenario_normal_rouvre_le_troncon(self):
        self.charger("route_fermee")
        self.charger("normal")
        self.assertEqual(TronconRoutier.objects.filter(est_ferme=True).count(), 0)
        self.assertEqual(TronconRoutier.objects.count(), 16)

    def test_scenario_inconnu_refuse(self):
        with self.assertRaises(CommandError):
            call_command("charger_scenario_reseau", "inconnu", stdout=StringIO())
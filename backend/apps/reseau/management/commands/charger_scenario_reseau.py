"""Charge un des 3 scénarios fictifs du réseau : normal, congestion, route_fermee (Serena).

Usage :
    python manage.py charger_scenario_reseau normal
    python manage.py charger_scenario_reseau congestion
    python manage.py charger_scenario_reseau route_fermee

La commande est idempotente (update_or_create) et peut être relancée pour changer de
scénario en direct pendant la soutenance. Toutes les données sont fictives.
"""

from django.core.management.base import BaseCommand
from django.db import transaction

from apps.reseau.models import PointRoutier, TronconRoutier

POINTS = [
    # (nom, quartier, repère, x, y)
    ("Bonanjo", "Bonanjo", "Place du Gouvernement", 10.0, 10.0),
    ("Akwa", "Akwa", "Carrefour Soudanaise", 25.0, 20.0),
    ("Bali", "Bali", "Rue Koumassi", 20.0, 8.0),
    ("Bonapriso", "Bonapriso", "Carrefour Armée de l'Air", 15.0, 3.0),
    ("Deido", "Deido", "Rond-point Deido", 35.0, 35.0),
    ("Bepanda", "Bepanda", "Carrefour Omnisports", 45.0, 28.0),
    ("Ndokotti", "Ndokotti", "Carrefour Ndokotti", 55.0, 22.0),
    ("Makepe", "Makepe", "Carrefour Lycée", 50.0, 48.0),
    ("Bonamoussadi", "Bonamoussadi", "Entrée Sable", 42.0, 60.0),
    ("Logbaba", "Logbaba", "Carrefour Total", 72.0, 25.0),
]

# Scénario "normal" : circulation globalement fluide, aucun tronçon fermé.
# (origine, destination, distance_km, duree_base_min, congestion, etat_route,
#  praticable_moto, praticable_vehicule_leger, double_sens)
TRONCONS_NORMAL = [
    ("Bonanjo", "Akwa", 2.1, 6.0, "fluide", "bon", True, True, True),
    ("Bonanjo", "Bali", 1.8, 5.0, "fluide", "bon", True, True, True),
    ("Bali", "Bonapriso", 1.6, 4.0, "fluide", "bon", True, True, True),
    ("Bali", "Akwa", 2.0, 6.0, "moderee", "bon", True, True, True),
    ("Akwa", "Deido", 2.4, 7.0, "moderee", "bon", True, True, True),
    ("Bonapriso", "Ndokotti", 5.8, 12.0, "fluide", "bon", True, True, True),
    ("Akwa", "Bepanda", 3.2, 8.0, "fluide", "bon", True, True, True),
    ("Deido", "Bonamoussadi", 4.1, 9.0, "fluide", "degrade", True, True, True),
    ("Deido", "Makepe", 3.6, 8.0, "fluide", "bon", True, True, True),
    ("Bepanda", "Makepe", 3.0, 6.0, "fluide", "bon", True, True, True),
    ("Bepanda", "Ndokotti", 2.2, 7.0, "moderee", "degrade", True, True, True),
    ("Makepe", "Bonamoussadi", 2.5, 5.0, "fluide", "bon", True, True, True),
    ("Ndokotti", "Makepe", 4.0, 9.0, "fluide", "bon", True, True, True),
    ("Ndokotti", "Logbaba", 3.5, 8.0, "fluide", "bon", True, True, True),
    ("Makepe", "Logbaba", 5.2, 11.0, "fluide", "bon", True, False, True),
    ("Bonamoussadi", "Logbaba", 6.5, 14.0, "fluide", "bon", True, True, False),
]

# Scénario "congestion" : (origine, destination) -> (congestion, etat_route)
# Le corridor Akwa - Deido - Bepanda se bouche : le plus court en km n'est plus le plus rapide.
ECARTS_CONGESTION = {
    ("Bonanjo", "Akwa"): ("moderee", "bon"),
    ("Bali", "Akwa"): ("forte", "degrade"),
    ("Akwa", "Deido"): ("forte", "degrade"),
    ("Bonapriso", "Ndokotti"): ("moderee", "bon"),
    ("Akwa", "Bepanda"): ("moderee", "bon"),
    ("Deido", "Bonamoussadi"): ("forte", "tres_degrade"),
    ("Deido", "Makepe"): ("moderee", "degrade"),
    ("Bepanda", "Ndokotti"): ("forte", "degrade"),
    ("Ndokotti", "Logbaba"): ("moderee", "degrade"),
}

# Scénario "route_fermee" : le tronçon endommagé est fermé et déclaré impraticable.
TRONCONS_FERMES = {("Deido", "Bonamoussadi")}

SCENARIOS = ("normal", "congestion", "route_fermee")


def _construire_troncons(scenario: str) -> list[dict]:
    resultat = []
    for (orig, dest, dist, duree, cong, etat, moto, vl, double) in TRONCONS_NORMAL:
        est_ferme = False
        if scenario == "congestion" and (orig, dest) in ECARTS_CONGESTION:
            cong, etat = ECARTS_CONGESTION[(orig, dest)]
        if scenario == "route_fermee" and (orig, dest) in TRONCONS_FERMES:
            est_ferme = True
            etat = "impraticable"
        resultat.append(
            {
                "origine": orig,
                "destination": dest,
                "defaults": {
                    "distance_km": dist,
                    "duree_base_min": duree,
                    "congestion": cong,
                    "etat_route": etat,
                    "praticable_moto": moto,
                    "praticable_vehicule_leger": vl,
                    "double_sens": double,
                    "est_ferme": est_ferme,
                },
            }
        )
    return resultat


class Command(BaseCommand):
    help = "Charge un scénario fictif du réseau routier (normal, congestion, route_fermee)."

    def add_arguments(self, parser):
        parser.add_argument("scenario", choices=SCENARIOS)

    @transaction.atomic
    def handle(self, *args, **options):
        scenario = options["scenario"]

        points = {}
        for nom, quartier, repere, x, y in POINTS:
            point, _ = PointRoutier.objects.update_or_create(
                nom=nom,
                defaults={"quartier": quartier, "repere": repere, "x": x, "y": y},
            )
            points[nom] = point

        troncons = _construire_troncons(scenario)
        for t in troncons:
            TronconRoutier.objects.update_or_create(
                origine=points[t["origine"]],
                destination=points[t["destination"]],
                defaults=t["defaults"],
            )

        ferms = sum(1 for t in troncons if t["defaults"]["est_ferme"])
        self.stdout.write(
            self.style.SUCCESS(
                f"Scénario '{scenario}' chargé : {len(points)} points, "
                f"{len(troncons)} tronçons, {ferms} fermé(s). Données fictives."
            )
        )
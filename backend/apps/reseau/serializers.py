"""Sérialiseurs du réseau routier fictif : validation stricte des poids (RG-03)."""

import math

from rest_framework import serializers

from apps.itineraires.ponderation import est_troncon_praticable
from apps.reseau.models import PointRoutier, TronconRoutier


def _poids_strictement_positif(valeur: float, libelle: str) -> float:
    """Dijkstra exige des poids finis et > 0 : tout le reste est refusé en 400."""
    if not math.isfinite(valeur):
        raise serializers.ValidationError(f"{libelle} doit être un nombre fini.")
    if valeur <= 0:
        raise serializers.ValidationError(
            f"{libelle} doit être strictement positive "
            "(un poids négatif ou nul est refusé pour Dijkstra)."
        )
    return valeur


class PointRoutierSerializer(serializers.ModelSerializer):
    """Point (nœud) du graphe. Le nom est unique."""

    class Meta:
        model = PointRoutier
        fields = ["id", "nom", "quartier", "repere", "x", "y", "cree_le"]
        read_only_fields = ["id", "cree_le"]

    def validate_x(self, valeur):
        if not math.isfinite(valeur):
            raise serializers.ValidationError("La coordonnée X doit être un nombre fini.")
        return valeur

    def validate_y(self, valeur):
        if not math.isfinite(valeur):
            raise serializers.ValidationError("La coordonnée Y doit être un nombre fini.")
        return valeur


class TronconRoutierSerializer(serializers.ModelSerializer):
    """Tronçon (arc). Les champs *_nom, libelle et praticable_pour sont calculés côté serveur."""

    origine_nom = serializers.CharField(source="origine.nom", read_only=True)
    destination_nom = serializers.CharField(source="destination.nom", read_only=True)
    libelle = serializers.SerializerMethodField()
    praticable_pour = serializers.SerializerMethodField()

    class Meta:
        model = TronconRoutier
        fields = [
            "id",
            "origine",
            "origine_nom",
            "destination",
            "destination_nom",
            "libelle",
            "distance_km",
            "duree_base_min",
            "congestion",
            "etat_route",
            "praticable_moto",
            "praticable_vehicule_leger",
            "praticable_pour",
            "double_sens",
            "est_ferme",
            "modifie_le",
        ]
        read_only_fields = ["id", "modifie_le"]

    def get_libelle(self, obj) -> str:
        fleche = "<->" if obj.double_sens else "->"
        return f"{obj.origine.nom} {fleche} {obj.destination.nom}"

    def get_praticable_pour(self, obj) -> dict:
        """Praticabilité effective (fermeture et état impraticable inclus) par type de véhicule."""
        return {
            type_v: est_troncon_praticable(
                est_ferme=obj.est_ferme,
                etat_route=obj.etat_route,
                praticable_moto=obj.praticable_moto,
                praticable_vehicule_leger=obj.praticable_vehicule_leger,
                type_vehicule=type_v,
            )
            for type_v in ("moto", "vehicule_leger")
        }

    def validate_distance_km(self, valeur):
        return _poids_strictement_positif(valeur, "La distance")

    def validate_duree_base_min(self, valeur):
        return _poids_strictement_positif(valeur, "La durée de base")

    def validate(self, attrs):
        instance = self.instance
        origine = attrs.get("origine", getattr(instance, "origine", None))
        destination = attrs.get("destination", getattr(instance, "destination", None))

        if origine is not None and destination is not None:
            if origine.pk == destination.pk:
                raise serializers.ValidationError(
                    {"destination": "L'origine et la destination doivent être distinctes."}
                )
            doublon = TronconRoutier.objects.filter(origine=origine, destination=destination)
            if instance is not None:
                doublon = doublon.exclude(pk=instance.pk)
            if doublon.exists():
                raise serializers.ValidationError(
                    {"destination": "Un tronçon existe déjà entre ces deux points (même sens)."}
                )
        return attrs
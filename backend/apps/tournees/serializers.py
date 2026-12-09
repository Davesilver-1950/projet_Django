"""Sérialiseurs DRF des tournées et de leurs étapes."""

from rest_framework import serializers

from apps.flotte.models import Colis, Livreur, Vehicule
from apps.reseau.models import PointRoutier
from apps.tournees.models import CritereOptimisation, EtapeTournee, Tournee


class TourneeCreationSerializer(serializers.Serializer):
    """Valide la demande de création d'une tournée."""

    date = serializers.DateField()
    livreur_id = serializers.PrimaryKeyRelatedField(
        source="livreur",
        queryset=Livreur.objects.select_related("utilisateur").all(),
    )
    vehicule_id = serializers.PrimaryKeyRelatedField(
        source="vehicule",
        queryset=Vehicule.objects.all(),
    )
    points_ids = serializers.ListField(
        child=serializers.IntegerField(min_value=1),
        min_length=2,
    )
    colis_ids = serializers.ListField(
        child=serializers.IntegerField(min_value=1),
        required=False,
        default=list,
        allow_empty=True,
    )
    critere = serializers.ChoiceField(
        choices=CritereOptimisation.choices,
        default=CritereOptimisation.DISTANCE,
    )

    def validate(self, attrs):
        livreur = attrs["livreur"]
        vehicule = attrs["vehicule"]
        points_ids = attrs["points_ids"]
        colis_ids = attrs["colis_ids"]

        if not livreur.disponible:
            raise serializers.ValidationError(
                {"livreur_id": "Le livreur sélectionné est indisponible."}
            )

        if len(set(points_ids)) != len(points_ids):
            raise serializers.ValidationError(
                {"points_ids": "Un point ne peut pas apparaître plusieurs fois."}
            )

        points = list(PointRoutier.objects.filter(id__in=points_ids))
        points_by_id = {point.id: point for point in points}
        missing_points = [point_id for point_id in points_ids if point_id not in points_by_id]
        if missing_points:
            raise serializers.ValidationError(
                {"points_ids": f"Point(s) routier(s) introuvable(s) : {missing_points}."}
            )

        if len(set(colis_ids)) != len(colis_ids):
            raise serializers.ValidationError(
                {"colis_ids": "Une référence de colis ne peut apparaître qu'une fois."}
            )

        colis = list(Colis.objects.filter(id__in=colis_ids))
        colis_by_id = {colis_item.id: colis_item for colis_item in colis}
        missing_colis = [colis_id for colis_id in colis_ids if colis_id not in colis_by_id]
        if missing_colis:
            raise serializers.ValidationError(
                {"colis_ids": f"Colis introuvable(s) : {missing_colis}."}
            )

        poids_total = sum(colis_item.poids_kg for colis_item in colis)
        if poids_total > vehicule.capacite_kg:
            raise serializers.ValidationError(
                {
                    "colis_ids": (
                        f"La charge totale ({poids_total:.2f} kg) dépasse la capacité "
                        f"du véhicule ({vehicule.capacite_kg:.2f} kg)."
                    )
                }
            )

        attrs["points"] = points_by_id
        attrs["colis"] = colis
        attrs["poids_total_kg"] = poids_total
        return attrs


class EtapeTourneeSerializer(serializers.ModelSerializer):
    point_nom = serializers.CharField(source="point_routier.nom", read_only=True)
    point_quartier = serializers.CharField(source="point_routier.quartier", read_only=True)
    troncon_id = serializers.IntegerField(source="troncon.id", read_only=True, allow_null=True)

    class Meta:
        model = EtapeTournee
        fields = [
            "rang",
            "point_routier",
            "point_nom",
            "point_quartier",
            "troncon_id",
            "distance_cumulee_km",
            "temps_cumule_min",
            "cout_cumule_fcfa",
        ]
        read_only_fields = fields


class TourneeDetailSerializer(serializers.ModelSerializer):
    livreur_nom = serializers.CharField(source="livreur.nom", read_only=True)
    vehicule_immatriculation = serializers.CharField(
        source="vehicule.immatriculation_fictif", read_only=True
    )
    colis_ids = serializers.PrimaryKeyRelatedField(
        source="colis", many=True, read_only=True
    )
    etapes = EtapeTourneeSerializer(many=True, read_only=True)

    class Meta:
        model = Tournee
        fields = [
            "id",
            "date",
            "point_depart",
            "livreur",
            "livreur_nom",
            "vehicule",
            "vehicule_immatriculation",
            "critere",
            "statut",
            "distance_totale_km",
            "temps_total_min",
            "cout_total_fcfa",
            "colis_ids",
            "etapes",
            "cree_le",
        ]
        read_only_fields = fields

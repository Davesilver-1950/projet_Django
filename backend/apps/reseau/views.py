"""API REST du réseau routier : points, tronçons, fermeture/réouverture (Serena)."""

from django.db.models import ProtectedError, Q
from rest_framework import status
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.viewsets import ModelViewSet

from apps.reseau.models import EtatRoute, NiveauCongestion, PointRoutier, TronconRoutier
from apps.reseau.permissions import LectureAuthentifieeEcritureGestion
from apps.reseau.serializers import PointRoutierSerializer, TronconRoutierSerializer


def _conflit(code: str, message: str, details: dict | None = None) -> Response:
    """Réponse 409 au format uniforme {"code", "message", "details"}."""
    return Response(
        {"code": code, "message": message, "details": details or {}},
        status=status.HTTP_409_CONFLICT,
    )


def _booleen(valeur: str, champ: str) -> bool:
    texte = valeur.strip().lower()
    if texte in ("1", "true", "oui"):
        return True
    if texte in ("0", "false", "non"):
        return False
    raise ValidationError({champ: f"'{champ}' doit valoir true ou false."})


class PointRoutierViewSet(ModelViewSet):
    """CRUD /api/reseau/points/ — filtres : ?quartier=, ?q= (recherche sur le nom)."""

    serializer_class = PointRoutierSerializer
    permission_classes = [LectureAuthentifieeEcritureGestion]

    def get_queryset(self):
        qs = PointRoutier.objects.all()
        quartier = self.request.query_params.get("quartier")
        if quartier:
            qs = qs.filter(quartier__icontains=quartier.strip())
        recherche = self.request.query_params.get("q")
        if recherche:
            qs = qs.filter(nom__icontains=recherche.strip())
        return qs

    def destroy(self, request, *args, **kwargs):
        point = self.get_object()
        try:
            point.delete()
        except ProtectedError:
            return _conflit(
                "SUPPRESSION_IMPOSSIBLE",
                "Ce point est utilisé par des points de livraison, tournées ou calculs : "
                "suppression refusée.",
            )
        return Response(status=status.HTTP_204_NO_CONTENT)


class TronconRoutierViewSet(ModelViewSet):
    """CRUD /api/reseau/troncons/ + actions fermer / rouvrir.

    Filtres : ?est_ferme=true|false, ?congestion=, ?etat_route=, ?point=<id> (origine ou destination).
    """

    serializer_class = TronconRoutierSerializer
    permission_classes = [LectureAuthentifieeEcritureGestion]

    def get_queryset(self):
        params = self.request.query_params
        qs = TronconRoutier.objects.select_related("origine", "destination")

        if params.get("est_ferme") not in (None, ""):
            qs = qs.filter(est_ferme=_booleen(params["est_ferme"], "est_ferme"))

        congestion = params.get("congestion")
        if congestion:
            if congestion not in NiveauCongestion.values:
                raise ValidationError({"congestion": f"Valeurs autorisées : {NiveauCongestion.values}."})
            qs = qs.filter(congestion=congestion)

        etat = params.get("etat_route")
        if etat:
            if etat not in EtatRoute.values:
                raise ValidationError({"etat_route": f"Valeurs autorisées : {EtatRoute.values}."})
            qs = qs.filter(etat_route=etat)

        point = params.get("point")
        if point:
            if not point.isdigit():
                raise ValidationError({"point": "'point' doit être un identifiant entier."})
            qs = qs.filter(Q(origine_id=int(point)) | Q(destination_id=int(point)))

        return qs

    @action(detail=True, methods=["post"], url_path="fermer")
    def fermer(self, request, pk=None):
        """Ferme le tronçon : il est immédiatement exclu de tous les calculs (RG-01)."""
        troncon = self.get_object()
        if troncon.est_ferme:
            return _conflit("TRONCON_DEJA_FERME", "Ce tronçon est déjà fermé.")
        troncon.est_ferme = True
        troncon.save(update_fields=["est_ferme", "modifie_le"])
        return Response(self.get_serializer(troncon).data)

    @action(detail=True, methods=["post"], url_path="rouvrir")
    def rouvrir(self, request, pk=None):
        """Rouvre le tronçon (sans changer son état de route)."""
        troncon = self.get_object()
        if not troncon.est_ferme:
            return _conflit("TRONCON_DEJA_OUVERT", "Ce tronçon n'est pas fermé.")
        troncon.est_ferme = False
        troncon.save(update_fields=["est_ferme", "modifie_le"])
        return Response(self.get_serializer(troncon).data)
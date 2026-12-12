"""Vues API REST des tournées et de leurs étapes."""

from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import RoleUtilisateur
from apps.accounts.permissions import IsGestionnaire
from apps.itineraires.services import calculer_et_sauvegarder_itineraire
from apps.tournees.models import EtapeTournee, Tournee
from apps.tournees.serializers import (
    TourneeCreationSerializer,
    TourneeDetailSerializer,
)


class TourneeCreationView(APIView):
    """POST /api/tournees/ — création d'une tournée par un gestionnaire."""

    permission_classes = [IsGestionnaire]

    @transaction.atomic
    def post(self, request):
        serializer = TourneeCreationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        resultat = calculer_et_sauvegarder_itineraire(
            points_ids=data["points_ids"],
            type_vehicule=data["vehicule"].type_vehicule,
            critere=data["critere"],
            user=request.user,
            enregistrer=False,
        )

        tournee = Tournee.objects.create(
            date=data["date"],
            point_depart=data["points"][data["points_ids"][0]],
            vehicule=data["vehicule"],
            livreur=data["livreur"],
            critere=data["critere"],
            distance_totale_km=resultat["distance_totale_km"],
            temps_total_min=resultat["temps_total_min"],
            cout_total_fcfa=resultat["cout_total_fcfa"],
        )
        tournee.colis.set(data["colis"])

        for etape in resultat["etapes"]:
            troncon_id = etape["troncon_id"]
            EtapeTournee.objects.create(
                tournee=tournee,
                rang=etape["rang"],
                point_routier_id=etape["destination_id"],
                troncon_id=troncon_id,
                distance_cumulee_km=etape["distance_cumulee_km"],
                temps_cumule_min=etape["temps_cumule_min"],
                cout_cumule_fcfa=etape["cout_cumule_fcfa"],
            )

        tournee = (
            Tournee.objects.select_related("livreur", "vehicule", "point_depart")
            .prefetch_related("colis", "etapes__point_routier", "etapes__troncon")
            .get(pk=tournee.pk)
        )
        return Response(TourneeDetailSerializer(tournee).data, status=status.HTTP_201_CREATED)


class TourneeDetailView(APIView):
    """GET /api/tournees/{id}/ — détail accessible au gestionnaire ou au livreur affecté."""

    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        tournee = get_object_or_404(
            Tournee.objects.select_related("livreur", "vehicule", "point_depart")
            .prefetch_related("colis", "etapes__point_routier", "etapes__troncon"),
            pk=pk,
        )
        is_manager = request.user.role in (
            RoleUtilisateur.ADMIN,
            RoleUtilisateur.GESTIONNAIRE,
        )
        is_assigned_driver = (
            request.user.role == RoleUtilisateur.LIVREUR
            and tournee.livreur.utilisateur_id == request.user.id
        )
        if not (is_manager or is_assigned_driver):
            from rest_framework.exceptions import PermissionDenied

            raise PermissionDenied("Cette tournée n'est pas affectée à votre compte.")

        return Response(TourneeDetailSerializer(tournee).data)

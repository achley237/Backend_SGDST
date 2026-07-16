from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated

from drf_spectacular.utils import (
    extend_schema,
    extend_schema_view,
    OpenApiResponse,
    OpenApiParameter,
)

from .models import Commande
from .serializers import CommandeSerializer
from messagerie.permissions import EstGestionnaireOuAdmin


@extend_schema_view(
    list=extend_schema(
        summary="Lister les commandes",
        description=(
            "Retourne la liste des commandes visibles par l'utilisateur connecté. "
            "Un client ne voit que ses propres commandes ; un gestionnaire/admin voit toutes les commandes."
        ),
        tags=["Commandes"],
        responses={200: CommandeSerializer(many=True)},
    ),
    retrieve=extend_schema(
        summary="Détail d'une commande",
        description="Retourne le détail d'une commande précise (client, gestionnaire, demande liée).",
        tags=["Commandes"],
        responses={200: CommandeSerializer},
    ),
)
class CommandeViewSet(viewsets.ReadOnlyModelViewSet):
    """
    /api/commandes/                 GET (liste)
    /api/commandes/<id>/            GET (détail)
    /api/commandes/<id>/confirmer/  POST (gestionnaire)
    /api/commandes/<id>/payer/      POST
    /api/commandes/<id>/expedier/   POST
    /api/commandes/<id>/livrer/     POST
    /api/commandes/<id>/annuler/    POST
    """
    serializer_class = CommandeSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        qs = Commande.objects.select_related('client', 'gestionnaire', 'demande')
        return qs.filter(client=user) if user.role == 'client' else qs

    def _transition(self, request, pk, methode_nom, libelle):
        commande = self.get_object()
        if request.user.role not in ('gestionnaire', 'admin'):
            return Response({"success": False, "message": "Action réservée aux gestionnaires."},
                             status=status.HTTP_403_FORBIDDEN)
        statut_avant = commande.statut
        getattr(commande, methode_nom)()
        commande.refresh_from_db()
        if commande.statut == statut_avant:
            return Response(
                {"success": False, "message": f"Transition impossible depuis le statut « {statut_avant} »."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return Response({"success": True, "message": f"Commande {libelle}.", "commande": CommandeSerializer(commande).data})

    @extend_schema(
        summary="Confirmer une commande",
        description="Fait transitionner la commande vers le statut « confirmée ». Réservé aux gestionnaires/admins.",
        tags=["Commandes"],
        request=None,
        responses={
            200: OpenApiResponse(description="Commande confirmée avec succès."),
            400: OpenApiResponse(description="Transition impossible depuis le statut actuel."),
            403: OpenApiResponse(description="Action réservée aux gestionnaires."),
        },
    )
    @action(detail=True, methods=['post'])
    def confirmer(self, request, pk=None):
        return self._transition(request, pk, 'confirmer', 'confirmée')

    @extend_schema(
        summary="Marquer une commande comme payée",
        description="Fait transitionner la commande vers le statut « payée ». Réservé aux gestionnaires/admins.",
        tags=["Commandes"],
        request=None,
        responses={
            200: OpenApiResponse(description="Commande payée avec succès."),
            400: OpenApiResponse(description="Transition impossible depuis le statut actuel."),
            403: OpenApiResponse(description="Action réservée aux gestionnaires."),
        },
    )
    @action(detail=True, methods=['post'])
    def payer(self, request, pk=None):
        return self._transition(request, pk, 'payer', 'payée')

    @extend_schema(
        summary="Marquer une commande comme expédiée",
        description="Fait transitionner la commande vers le statut « expédiée ». Réservé aux gestionnaires/admins.",
        tags=["Commandes"],
        request=None,
        responses={
            200: OpenApiResponse(description="Commande expédiée avec succès."),
            400: OpenApiResponse(description="Transition impossible depuis le statut actuel."),
            403: OpenApiResponse(description="Action réservée aux gestionnaires."),
        },
    )
    @action(detail=True, methods=['post'])
    def expedier(self, request, pk=None):
        return self._transition(request, pk, 'expedier', 'expédiée')

    @extend_schema(
        summary="Marquer une commande comme livrée",
        description="Fait transitionner la commande vers le statut « livrée ». Réservé aux gestionnaires/admins.",
        tags=["Commandes"],
        request=None,
        responses={
            200: OpenApiResponse(description="Commande livrée avec succès."),
            400: OpenApiResponse(description="Transition impossible depuis le statut actuel."),
            403: OpenApiResponse(description="Action réservée aux gestionnaires."),
        },
    )
    @action(detail=True, methods=['post'])
    def livrer(self, request, pk=None):
        return self._transition(request, pk, 'livrer', 'livrée')

    @extend_schema(
        summary="Annuler une commande",
        description="Fait transitionner la commande vers le statut « annulée ». Réservé aux gestionnaires/admins.",
        tags=["Commandes"],
        request=None,
        responses={
            200: OpenApiResponse(description="Commande annulée avec succès."),
            400: OpenApiResponse(description="Transition impossible depuis le statut actuel."),
            403: OpenApiResponse(description="Action réservée aux gestionnaires."),
        },
    )
    @action(detail=True, methods=['post'])
    def annuler(self, request, pk=None):
        return self._transition(request, pk, 'annuler', 'annulée')
from django.db.models import Q
from django.utils import timezone
from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated

from transit.models import Transit
from drf_spectacular.utils import (
    extend_schema, extend_schema_view, OpenApiResponse, OpenApiParameter, OpenApiTypes,
)
from .models import Commande
from .serializers import CommandeSerializer, CommandeDetailSerializer, CommandeTransportUpdateSerializer
from messagerie.permissions import EstGestionnaireOuAdmin
from messagerie.models import Notification


@extend_schema_view(
    list=extend_schema(
        summary="Lister les commandes",
        description="Client : ses commandes uniquement. Gestionnaire/Admin : toutes, avec recherche/filtres.",
        tags=["Commandes"],
        parameters=[
            OpenApiParameter(name='q', type=OpenApiTypes.STR, location=OpenApiParameter.QUERY, required=False),
            OpenApiParameter(name='statut', type=OpenApiTypes.STR, location=OpenApiParameter.QUERY, required=False),
            OpenApiParameter(name='date_debut', type=OpenApiTypes.DATE, location=OpenApiParameter.QUERY, required=False),
            OpenApiParameter(name='date_fin', type=OpenApiTypes.DATE, location=OpenApiParameter.QUERY, required=False),
        ],
        responses={200: CommandeSerializer(many=True)},
    ),
    retrieve=extend_schema(summary="Détail d'une commande", tags=["Commandes"], responses={200: CommandeDetailSerializer}),
)
class CommandeViewSet(viewsets.ReadOnlyModelViewSet):
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        qs = Commande.objects.select_related('client', 'gestionnaire', 'demande').prefetch_related('demande__devis')
        if user.role == 'client':
            qs = qs.filter(client=user)

        q = self.request.query_params.get('q', '').strip()
        if q:
            filtre = (
                Q(reference__icontains=q) |
                Q(client__nom__icontains=q) |
                Q(client__prenom__icontains=q) |
                Q(demande__devis__produit__icontains=q)
            )
            if q.isdigit():
                filtre |= Q(id=int(q)) | Q(demande_id=int(q))
            qs = qs.filter(filtre).distinct()

        statut = self.request.query_params.get('statut')
        if statut:
            qs = qs.filter(statut=statut)

        date_debut = self.request.query_params.get('date_debut')
        if date_debut:
            qs = qs.filter(date_creation__date__gte=date_debut)

        date_fin = self.request.query_params.get('date_fin')
        if date_fin:
            qs = qs.filter(date_creation__date__lte=date_fin)

        return qs.order_by('-date_creation')

    def get_serializer_class(self):
        return CommandeDetailSerializer if self.action == 'retrieve' else CommandeSerializer

    @extend_schema(
        summary="Changer le statut (progression uniquement, gestionnaire)",
        tags=["Commandes"],
        request={"application/json": {"type": "object", "properties": {"statut": {"type": "string", "enum": ["confirmee", "expediee", "livree"]}}, "required": ["statut"]}},
        responses={
            200: OpenApiResponse(description="Statut mis à jour."),
            400: OpenApiResponse(description="Statut invalide ou retour en arrière refusé."),
            403: OpenApiResponse(description="Réservé aux gestionnaires."),
        },
    )
    @action(detail=True, methods=['patch'], permission_classes=[IsAuthenticated, EstGestionnaireOuAdmin])
    def changer_statut(self, request, pk=None):
        commande = self.get_object()
        nouveau_statut = request.data.get('statut')

        if nouveau_statut not in Commande.ORDRE_STATUTS:
            return Response(
                {"success": False, "message": "Statut invalide. Utilisez 'confirmee', 'expediee' ou 'livree' (l'annulation se fait via l'action dédiée)."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if commande.statut == Commande.Statut.ANNULEE:
            return Response(
                {"success": False, "message": "Cette commande est annulée, son statut ne peut plus être modifié."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        statut_avant = commande.statut

        if commande.statut in Commande.ORDRE_STATUTS:
            index_actuel = Commande.ORDRE_STATUTS.index(commande.statut)
        else:
            index_actuel = 0
        index_nouveau = Commande.ORDRE_STATUTS.index(nouveau_statut)

        if index_nouveau < index_actuel:
            return Response(
                {"success": False, "message": "Impossible de revenir à un statut précédent."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        commande.statut = nouveau_statut
        commande.save(update_fields=['statut', 'date_mise_a_jour'])

        # Notification client explicite — uniquement si le statut a réellement changé.
        if nouveau_statut != statut_avant:
            messages_statut = {
                Commande.Statut.EXPEDIEE: f"Votre commande {commande.reference} a été expédiée.",
                Commande.Statut.LIVREE: f"Votre commande {commande.reference} a été livrée.",
            }
            texte = messages_statut.get(nouveau_statut)
            if texte:
                Notification.objects.create(
                    destinataire=commande.client,
                    type=Notification.Type.COMMANDE_STATUT,
                    texte=texte,
                    conversation=commande.demande.conversation,
                )

        if nouveau_statut == Commande.Statut.EXPEDIEE and not hasattr(commande, 'transit'):
            Transit.objects.create(
                commande=commande,
                statut_transit=Transit.StatutTransit.EN_PREPARATION,
                date_en_preparation=timezone.now(),
            )

        return Response({
            "success": True,
            "message": "Statut de la commande mis à jour.",
            "commande": CommandeDetailSerializer(commande).data,
        })

    @extend_schema(
        summary="Annuler une commande",
        tags=["Commandes"], request=None,
        responses={
            200: OpenApiResponse(description="Commande annulée."),
            400: OpenApiResponse(description="Annulation impossible depuis le statut actuel."),
            403: OpenApiResponse(description="Réservé aux gestionnaires."),
        },
    )
    @action(detail=True, methods=['post'], permission_classes=[IsAuthenticated, EstGestionnaireOuAdmin])
    def annuler(self, request, pk=None):
        commande = self.get_object()
        if commande.statut in (Commande.Statut.LIVREE, Commande.Statut.ANNULEE):
            return Response(
                {"success": False, "message": "Cette commande ne peut plus être annulée."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        commande.annuler()

        Notification.objects.create(
            destinataire=commande.client,
            type=Notification.Type.COMMANDE_STATUT,
            texte=f"Votre commande {commande.reference} a été annulée.",
            conversation=commande.demande.conversation,
        )

        return Response({"success": True, "message": "Commande annulée.", "commande": CommandeSerializer(commande).data})

    @extend_schema(
        summary="Renseigner le transport (gestionnaire)",
        tags=["Commandes"], request=CommandeTransportUpdateSerializer,
        responses={200: OpenApiResponse(description="Informations de transport mises à jour."), 403: OpenApiResponse(description="Réservé aux gestionnaires.")},
    )
    @action(detail=True, methods=['patch'], permission_classes=[IsAuthenticated, EstGestionnaireOuAdmin])
    def transport(self, request, pk=None):
        commande = self.get_object()
        avait_deja_transport = bool(commande.moyen_transport)

        serializer = CommandeTransportUpdateSerializer(commande, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()

        if not avait_deja_transport and commande.moyen_transport:
            Notification.objects.create(
                destinataire=commande.client,
                type=Notification.Type.COMMANDE_STATUT,
                texte=(
                    f"Le transport de votre commande {commande.reference} a été défini : "
                    f"{commande.get_moyen_transport_display()}"
                    + (f", délai estimé {commande.duree_estimee_jours} jours." if commande.duree_estimee_jours else ".")
                ),
                conversation=commande.demande.conversation,
            )

        return Response({
            "success": True,
            "message": "Informations de transport mises à jour.",
            "commande": CommandeDetailSerializer(commande).data,
        })
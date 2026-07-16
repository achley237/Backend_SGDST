from django.shortcuts import get_object_or_404
from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from channels.layers import get_channel_layer
from asgiref.sync import async_to_sync

from drf_spectacular.utils import (
    extend_schema,
    extend_schema_view,
    OpenApiResponse,
    OpenApiParameter,
    OpenApiTypes,
)

from .models import Conversation, Demande, Message, Notification
from .serializers import (
    ConversationSerializer, DemandeSerializer, DemandeCreateSerializer,
    DemandeUpdateSerializer, MessageSerializer, MessageCreateSerializer,
    NotificationSerializer,
)
from .permissions import EstClient, EstGestionnaireOuAdmin
from users.models import Utilisateur


def _diffuser_conversation(conversation_id, event_type, payload):
    """Envoie un événement WebSocket au groupe de la conversation."""
    channel_layer = get_channel_layer()
    async_to_sync(channel_layer.group_send)(
        f'conversation_{conversation_id}',
        {'type': event_type, 'payload': payload},
    )


def _notifier_gestionnaires(texte, conversation, type_notif):
    """Notifie TOUS les gestionnaires (boîte partagée, pas d'assignation)."""
    gestionnaires = Utilisateur.objects.filter(role=Utilisateur.Role.GESTIONNAIRE, est_active=True)
    channel_layer = get_channel_layer()
    for gestionnaire in gestionnaires:
        notif = Notification.objects.create(
            destinataire=gestionnaire, type=type_notif, texte=texte, conversation=conversation,
        )
        async_to_sync(channel_layer.group_send)(
            f'user_{gestionnaire.id}',
            {'type': 'notification.recue', 'payload': NotificationSerializer(notif).data},
        )


@extend_schema_view(
    list=extend_schema(
        summary="Lister les conversations",
        description=(
            "Client : retourne uniquement SA conversation (créée automatiquement si elle n'existe pas encore). "
            "Gestionnaire/Admin : retourne TOUTES les conversations (boîte partagée)."
        ),
        tags=["Messagerie - Conversations"],
        responses={200: ConversationSerializer(many=True)},
    ),
    retrieve=extend_schema(
        summary="Détail d'une conversation",
        tags=["Messagerie - Conversations"],
        responses={200: ConversationSerializer},
    ),
)
class ConversationViewSet(viewsets.ReadOnlyModelViewSet):
    """
    Client : voit uniquement SA conversation (créée à la volée si absente).
    Gestionnaire/Admin : voit TOUTES les conversations (boîte partagée).
    """
    serializer_class = ConversationSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        if user.role == Utilisateur.Role.CLIENT:
            Conversation.objects.get_or_create(client=user)
            return Conversation.objects.filter(client=user)
        return Conversation.objects.all()

    @extend_schema(
        summary="Récupérer ma conversation (client)",
        description="Retourne (et crée si besoin) la conversation du client connecté. Réservé aux clients.",
        tags=["Messagerie - Conversations"],
        responses={200: ConversationSerializer},
    )
    @action(detail=False, methods=['get'], permission_classes=[IsAuthenticated, EstClient])
    def ma_conversation(self, request):
        conversation, _ = Conversation.objects.get_or_create(client=request.user)
        return Response(ConversationSerializer(conversation).data)


@extend_schema_view(
    list=extend_schema(
        summary="Lister les messages d'une conversation",
        description="Retourne les messages, filtrables par conversation via le paramètre `conversation`.",
        tags=["Messagerie - Messages"],
        parameters=[
            OpenApiParameter(
                name='conversation',
                type=OpenApiTypes.INT,
                location=OpenApiParameter.QUERY,
                required=False,
                description="ID de la conversation dont on veut récupérer les messages.",
            ),
        ],
        responses={200: MessageSerializer(many=True)},
    ),
    retrieve=extend_schema(
        summary="Détail d'un message",
        tags=["Messagerie - Messages"],
        responses={200: MessageSerializer},
    ),
    create=extend_schema(
        summary="Envoyer un message",
        description="Crée un nouveau message (texte, image ou fichier) dans une conversation.",
        tags=["Messagerie - Messages"],
        request=MessageCreateSerializer,
        responses={201: MessageSerializer},
    ),
    update=extend_schema(
        summary="Modifier un message",
        tags=["Messagerie - Messages"],
        responses={200: MessageSerializer},
    ),
    partial_update=extend_schema(
        summary="Modifier partiellement un message",
        tags=["Messagerie - Messages"],
        responses={200: MessageSerializer},
    ),
    destroy=extend_schema(
        summary="Supprimer un message",
        tags=["Messagerie - Messages"],
        responses={204: OpenApiResponse(description="Message supprimé.")},
    ),
)
class MessageViewSet(viewsets.ModelViewSet):
    """
    /api/messagerie/messages/?conversation=<id>   GET
    /api/messagerie/messages/                      POST (texte / image / fichier)
    """
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        qs = Message.objects.select_related('auteur', 'demande').order_by('date_envoi')
        conversation_id = self.request.query_params.get('conversation')
        if conversation_id:
            qs = qs.filter(conversation_id=conversation_id)
        user = self.request.user
        if user.role == Utilisateur.Role.CLIENT:
            qs = qs.filter(conversation__client=user)
        return qs

    def get_serializer_class(self):
        return MessageCreateSerializer if self.request.method == 'POST' else MessageSerializer

    def perform_create(self, serializer):
        message = serializer.save()
        payload = MessageSerializer(message).data
        _diffuser_conversation(message.conversation_id, 'message.recu', payload)

        if message.auteur.role == Utilisateur.Role.CLIENT:
            _notifier_gestionnaires(
                f"Nouveau message de {message.auteur.nom_complet}",
                message.conversation,
                Notification.Type.NOUVEAU_MESSAGE,
            )
        else:
            channel_layer = get_channel_layer()
            async_to_sync(channel_layer.group_send)(
                f'user_{message.conversation.client_id}',
                {'type': 'message.recu', 'payload': payload},
            )


@extend_schema_view(
    list=extend_schema(
        summary="Lister mes demandes (Mon dossier)",
        description="Client : retourne ses demandes. Gestionnaire/Admin : retourne toutes les demandes.",
        tags=["Messagerie - Demandes"],
        responses={200: DemandeSerializer(many=True)},
    ),
    retrieve=extend_schema(
        summary="Détail d'une demande",
        tags=["Messagerie - Demandes"],
        responses={200: DemandeSerializer},
    ),
    create=extend_schema(
        summary="Créer une demande (client)",
        description=(
            "Le client crée une demande avec un ou plusieurs articles en une seule requête. "
            "Réservé aux clients."
        ),
        tags=["Messagerie - Demandes"],
        request=DemandeCreateSerializer,
        responses={201: DemandeSerializer},
    ),
    update=extend_schema(
        summary="Modifier une demande (client)",
        description=(
            "Remplace intégralement la liste des articles d'une demande encore modifiable "
            "(statut « en_attente »). Réservé aux clients."
        ),
        tags=["Messagerie - Demandes"],
        request=DemandeUpdateSerializer,
        responses={200: DemandeSerializer},
    ),
    partial_update=extend_schema(
        summary="Modifier partiellement une demande (client)",
        tags=["Messagerie - Demandes"],
        request=DemandeUpdateSerializer,
        responses={200: DemandeSerializer},
    ),
    destroy=extend_schema(
        summary="Supprimer une demande",
        tags=["Messagerie - Demandes"],
        responses={204: OpenApiResponse(description="Demande supprimée.")},
    ),
)
class DemandeViewSet(viewsets.ModelViewSet):
    """
    /api/messagerie/demandes/          GET (liste — Mon dossier) / POST (créer, client)
    /api/messagerie/demandes/<id>/     GET / PATCH (modifier articles tant que modifiable)
    """
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        qs = Demande.objects.prefetch_related('articles').select_related('client', 'conversation')
        user = self.request.user
        if user.role == Utilisateur.Role.CLIENT:
            return qs.filter(client=user)
        return qs

    def get_serializer_class(self):
        if self.request.method == 'POST':
            return DemandeCreateSerializer
        if self.request.method in ('PATCH', 'PUT'):
            return DemandeUpdateSerializer
        return DemandeSerializer

    def get_permissions(self):
        if self.request.method in ('POST', 'PATCH', 'PUT'):
            return [IsAuthenticated(), EstClient()]
        return [IsAuthenticated()]

    def perform_create(self, serializer):
        demande = serializer.save()

        message = Message.objects.create(
            conversation=demande.conversation,
            auteur=demande.client,
            type=Message.Type.DEMANDE,
            contenu="Nouvelle demande envoyée.",
            demande=demande,
        )
        payload = MessageSerializer(message).data
        _diffuser_conversation(demande.conversation_id, 'message.recu', payload)

        _notifier_gestionnaires(
            f"Nouvelle demande de {demande.client.nom_complet}",
            demande.conversation,
            Notification.Type.NOUVELLE_DEMANDE,
        )


@extend_schema_view(
    list=extend_schema(
        summary="Lister mes notifications",
        description="Retourne les notifications de l'utilisateur connecté.",
        tags=["Messagerie - Notifications"],
        responses={200: NotificationSerializer(many=True)},
    ),
    retrieve=extend_schema(
        summary="Détail d'une notification",
        tags=["Messagerie - Notifications"],
        responses={200: NotificationSerializer},
    ),
)
class NotificationViewSet(viewsets.ReadOnlyModelViewSet):
    """
    /api/messagerie/notifications/             GET (les miennes)
    /api/messagerie/notifications/<id>/marquer-lu/  POST
    """
    serializer_class = NotificationSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return Notification.objects.filter(destinataire=self.request.user)

    @extend_schema(
        summary="Marquer une notification comme lue",
        tags=["Messagerie - Notifications"],
        request=None,
        responses={200: OpenApiResponse(description="Notification marquée comme lue.")},
    )
    @action(detail=True, methods=['post'])
    def marquer_lu(self, request, pk=None):
        notif = get_object_or_404(Notification, pk=pk, destinataire=request.user)
        notif.lu = True
        notif.save(update_fields=['lu'])
        return Response({"success": True})


@extend_schema(
    summary="Mon dossier (client)",
    description=(
        "Vue agrégée pour l'onglet « Mon dossier » côté client : "
        "infos de profil + liste des demandes avec leur statut."
    ),
    tags=["Client"],
    responses={
        200: OpenApiResponse(
            description="Profil du client et liste de ses demandes.",
        ),
    },
)
class MonDossierView(APIView):
    """
    GET /api/client/mon-dossier/
    Vue agrégée pour l'onglet "Mon dossier" côté client :
    infos de profil + liste des demandes avec leur statut.
    """
    permission_classes = [IsAuthenticated, EstClient]

    def get(self, request):
        client = request.user
        demandes = Demande.objects.filter(client=client).prefetch_related('articles').order_by('-date_creation')

        return Response({
            "success": True,
            "profil": {
                "nom": client.nom,
                "prenom": client.prenom,
                "email": client.email,
                "telephone": getattr(client, 'telephone', ''),
                "adresse": getattr(client, 'adresse', ''),
                "pays": getattr(client, 'pays', ''),
            },
            "demandes": DemandeSerializer(demandes, many=True).data,
        })
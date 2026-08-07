from django.shortcuts import get_object_or_404
from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.parsers import MultiPartParser, FormParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

import cloudinary.uploader

from .models import Conversation, Demande, Message, Notification
from .serializers import (
    ConversationSerializer, DemandeSerializer, DemandeCreateSerializer,
    DemandeUpdateSerializer, MessageSerializer, MessageCreateSerializer,
    NotificationSerializer,
)
from .permissions import EstClient, EstGestionnaireOuAdmin
from .utils import diffuser_conversation, notifier_utilisateur, notifier_gestionnaires
from users.models import Utilisateur


class ConversationViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = ConversationSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        if user.role == Utilisateur.Role.CLIENT:
            Conversation.objects.get_or_create(client=user)
            return Conversation.objects.filter(client=user)
        return Conversation.objects.all()

    @action(detail=False, methods=['get'], permission_classes=[IsAuthenticated, EstClient])
    def ma_conversation(self, request):
        conversation, _ = Conversation.objects.get_or_create(client=request.user)
        return Response(ConversationSerializer(conversation, context={'request': request}).data)

    @action(detail=True, methods=['post'])
    def marquer_lu(self, request, pk=None):
        conversation = self.get_object()
        qs = conversation.messages.filter(lu=False)
        if request.user.role == 'client':
            qs = qs.exclude(auteur__role='client')
        else:
            qs = qs.filter(auteur__role='client')
        qs.update(lu=True)
        return Response({"success": True})


class MessageViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        qs = Message.objects.select_related('auteur', 'demande', 'commande').order_by('date_envoi')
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
        diffuser_conversation(message.conversation_id, 'message.recu', payload)

        if message.auteur.role == Utilisateur.Role.CLIENT:
            notifier_gestionnaires(
                f"Nouveau message de {message.auteur.nom_complet}",
                message.conversation,
                Notification.Type.NOUVEAU_MESSAGE,
            )
        else:
            notifier_utilisateur(message.conversation.client_id, 'message.recu', payload)


class MessageUploadView(APIView):
    """
    POST /api/messagerie/messages/upload/
    multipart/form-data : conversation (id), fichier, commande (id, optionnel),
                           est_bordereau (bool, optionnel — gestionnaire uniquement)
    """
    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request):
        conversation_id = request.data.get('conversation')
        fichier = request.FILES.get('fichier')

        if not conversation_id or not fichier:
            return Response(
                {"success": False, "message": "conversation et fichier sont requis."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        conversation = get_object_or_404(Conversation, pk=conversation_id)

        if request.user.role == Utilisateur.Role.CLIENT and conversation.client_id != request.user.id:
            return Response(
                {"success": False, "message": "Cette conversation ne vous appartient pas."},
                status=status.HTTP_403_FORBIDDEN,
            )

        # ── Bordereau : réservé au gestionnaire/admin ──
        est_bordereau = str(request.data.get('est_bordereau', 'false')).lower() in ('true', '1', 'on')
        commande = None
        if request.user.role == Utilisateur.Role.CLIENT:
            est_bordereau = False
        elif est_bordereau:
            commande_id = request.data.get('commande')
            if not commande_id:
                return Response(
                    {"success": False, "message": "Sélectionnez la commande associée au bordereau."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            from commandes.models import Commande
            commande = get_object_or_404(Commande, pk=commande_id)
            if commande.client_id != conversation.client_id:
                return Response(
                    {"success": False, "message": "Cette commande n'appartient pas à ce client."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

        est_image = (fichier.content_type or '').startswith('image/')
        type_message = Message.Type.IMAGE if est_image else Message.Type.FICHIER

        resultat = cloudinary.uploader.upload(
            fichier,
            resource_type='image' if est_image else 'raw',
            folder='sgdst/messagerie',
        )
        url = resultat.get('secure_url')

        contenu = f"Bordereau — {commande.reference}" if (est_bordereau and commande) else fichier.name

        message = Message.objects.create(
            conversation=conversation,
            auteur=request.user,
            type=type_message,
            contenu=contenu,
            fichier_url=url,
            commande=commande,
            est_bordereau=est_bordereau,
        )

        payload = MessageSerializer(message).data
        diffuser_conversation(conversation.id, 'message.recu', payload)

        if request.user.role == Utilisateur.Role.CLIENT:
            notifier_gestionnaires(
                f"{request.user.nom_complet} a envoyé un fichier",
                conversation,
                Notification.Type.NOUVEAU_MESSAGE,
            )
        else:
            notifier_utilisateur(conversation.client_id, 'message.recu', payload)

        return Response(payload, status=status.HTTP_201_CREATED)


class DemandeViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        qs = Demande.objects.prefetch_related('articles').select_related('client', 'conversation')
        user = self.request.user
        if user.role == Utilisateur.Role.CLIENT:
            return qs.filter(client=user)

        client_id = self.request.query_params.get('client')
        if client_id:
            qs = qs.filter(client_id=client_id)

        statut = self.request.query_params.get('statut')
        if statut:
            qs = qs.filter(statut=statut)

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
        diffuser_conversation(demande.conversation_id, 'message.recu', payload)

        notifier_gestionnaires(
            f"Nouvelle demande de {demande.client.nom_complet}",
            demande.conversation,
            Notification.Type.NOUVELLE_DEMANDE,
        )


class NotificationViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = NotificationSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return Notification.objects.filter(destinataire=self.request.user)

    @action(detail=True, methods=['post'])
    def marquer_lu(self, request, pk=None):
        notif = get_object_or_404(Notification, pk=pk, destinataire=request.user)
        notif.lu = True
        notif.save(update_fields=['lu'])
        return Response({"success": True})


class MonDossierView(APIView):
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
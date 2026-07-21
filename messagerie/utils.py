from channels.layers import get_channel_layer
from asgiref.sync import async_to_sync


def diffuser_conversation(conversation_id, event_type, payload):
    """Envoie un événement WebSocket au groupe de la conversation."""
    channel_layer = get_channel_layer()
    async_to_sync(channel_layer.group_send)(
        f'conversation_{conversation_id}',
        {'type': event_type, 'payload': payload},
    )


def notifier_utilisateur(user_id, event_type, payload):
    """Envoie un événement WebSocket personnel à un utilisateur (canal notifications)."""
    channel_layer = get_channel_layer()
    async_to_sync(channel_layer.group_send)(
        f'user_{user_id}',
        {'type': event_type, 'payload': payload},
    )


def notifier_gestionnaires(texte, conversation, type_notif):
    """Notifie TOUS les gestionnaires actifs (boîte partagée, pas d'assignation)."""
    from users.models import Utilisateur
    from .models import Notification
    from .serializers import NotificationSerializer

    gestionnaires = Utilisateur.objects.filter(role=Utilisateur.Role.GESTIONNAIRE, est_active=True)
    for gestionnaire in gestionnaires:
        notif = Notification.objects.create(
            destinataire=gestionnaire, type=type_notif, texte=texte, conversation=conversation,
        )
        notifier_utilisateur(gestionnaire.id, 'notification.recue', NotificationSerializer(notif).data)
import json
from channels.generic.websocket import AsyncJsonWebsocketConsumer


class ConversationConsumer(AsyncJsonWebsocketConsumer):
    """
    WebSocket pour une conversation précise.
    URL : ws://.../ws/conversations/<conversation_id>/
    """

    async def connect(self):
        self.conversation_id = self.scope['url_route']['kwargs']['conversation_id']
        self.group_name = f'conversation_{self.conversation_id}'
        await self.channel_layer.group_add(self.group_name, self.channel_name)
        await self.accept()

    async def disconnect(self, close_code):
        await self.channel_layer.group_discard(self.group_name, self.channel_name)

    async def message_recu(self, event):
        await self.send_json(event['payload'])


class NotificationConsumer(AsyncJsonWebsocketConsumer):
    """
    WebSocket personnel pour les notifications d'un utilisateur.
    URL : ws://.../ws/notifications/<user_id>/
    """

    async def connect(self):
        self.user_id = self.scope['url_route']['kwargs']['user_id']
        self.group_name = f'user_{self.user_id}'
        await self.channel_layer.group_add(self.group_name, self.channel_name)
        await self.accept()

    async def disconnect(self, close_code):
        await self.channel_layer.group_discard(self.group_name, self.channel_name)

    async def notification_recue(self, event):
        await self.send_json(event['payload'])

    async def message_recu(self, event):
        await self.send_json(event['payload'])
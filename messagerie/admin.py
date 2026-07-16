from django.contrib import admin
from .models import Conversation, Message, Demande, ArticleDemande, Notification


class ArticleDemandeInline(admin.TabularInline):
    model = ArticleDemande
    extra = 0


@admin.register(Demande)
class DemandeAdmin(admin.ModelAdmin):
    list_display = ['id', 'client', 'statut', 'date_creation']
    list_filter = ['statut']
    inlines = [ArticleDemandeInline]


@admin.register(Conversation)
class ConversationAdmin(admin.ModelAdmin):
    list_display = ['id', 'client', 'date_creation', 'derniere_activite']


@admin.register(Message)
class MessageAdmin(admin.ModelAdmin):
    list_display = ['id', 'conversation', 'auteur', 'type', 'date_envoi']
    list_filter = ['type']


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ['id', 'destinataire', 'type', 'lu', 'date_creation']
    list_filter = ['type', 'lu']
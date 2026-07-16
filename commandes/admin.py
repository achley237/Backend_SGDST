from django.contrib import admin
from .models import Commande


@admin.register(Commande)
class CommandeAdmin(admin.ModelAdmin):
    list_display = ['reference', 'client', 'montant_total', 'statut', 'date_creation']
    list_filter = ['statut']
    search_fields = ['reference', 'client__nom', 'client__prenom']
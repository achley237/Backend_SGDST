from django.contrib import admin
from .models import Devis


@admin.register(Devis)
class DevisAdmin(admin.ModelAdmin):
    list_display = ['id', 'demande', 'produit', 'quantite', 'prix_total', 'statut', 'gestionnaire']
    list_filter = ['statut']
    search_fields = ['produit', 'client__nom', 'client__prenom']
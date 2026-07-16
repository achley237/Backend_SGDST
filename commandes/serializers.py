from rest_framework import serializers
from .models import Commande


class CommandeSerializer(serializers.ModelSerializer):
    statut_libelle = serializers.CharField(source='get_statut_display', read_only=True)
    client_nom = serializers.CharField(source='client.nom_complet', read_only=True)

    class Meta:
        model = Commande
        fields = [
            'id', 'reference', 'client', 'client_nom', 'gestionnaire', 'demande',
            'montant_total', 'statut', 'statut_libelle', 'date_creation', 'date_mise_a_jour',
        ]
        read_only_fields = ['reference', 'client', 'demande', 'montant_total']
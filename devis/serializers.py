from rest_framework import serializers
from .models import Devis


class DevisSerializer(serializers.ModelSerializer):
    statut_libelle = serializers.CharField(source='get_statut_display', read_only=True)
    produit_demande = serializers.CharField(source='article_demande.nom_article', read_only=True, default=None)

    class Meta:
        model = Devis
        fields = [
            'id', 'demande', 'article_demande', 'produit_demande', 'client', 'gestionnaire',
            'produit', 'quantite', 'prix_unitaire', 'frais_transport', 'commission',
            'prix_total', 'statut', 'statut_libelle', 'fichier_pdf',
            'date_creation', 'date_mise_a_jour',
        ]
        read_only_fields = ['client', 'gestionnaire', 'prix_total', 'statut', 'fichier_pdf']


class DevisCreateSerializer(serializers.ModelSerializer):
    """Le gestionnaire crée une ligne de devis pour un article d'une demande."""

    class Meta:
        model = Devis
        fields = [
            'demande', 'article_demande', 'produit', 'quantite',
            'prix_unitaire', 'frais_transport', 'commission',
        ]

    def create(self, validated_data):
        validated_data['gestionnaire'] = self.context['request'].user
        return super().create(validated_data)
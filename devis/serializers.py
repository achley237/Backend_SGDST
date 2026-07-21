from rest_framework import serializers
from .models import Devis


class DevisSerializer(serializers.ModelSerializer):
    statut_libelle = serializers.CharField(source='get_statut_display', read_only=True)
    produit_demande = serializers.CharField(source='article_demande.nom_article', read_only=True, default=None)
    commission = serializers.SerializerMethodField()
    client_nom = serializers.SerializerMethodField()
    conversation_id = serializers.IntegerField(source='demande.conversation_id', read_only=True, default=None)
    date_etablissement = serializers.SerializerMethodField()

    class Meta:
        model = Devis
        fields = [
            'id', 'demande', 'article_demande', 'produit_demande', 'client', 'client_nom',
            'gestionnaire', 'conversation_id', 'produit', 'quantite', 'prix_unitaire',
            'frais_transport', 'commission', 'nom_destinataire', 'prix_total', 'statut',
            'statut_libelle', 'fichier_pdf', 'date_creation', 'date_mise_a_jour',
            'date_etablissement',
        ]
        read_only_fields = ['client', 'gestionnaire', 'prix_total', 'statut', 'fichier_pdf']

    def get_commission(self, obj) -> float | None:
        request = self.context.get('request')
        if request and getattr(request.user, 'role', None) == 'client':
          return None
        return obj.commission

    def get_client_nom(self, obj) -> str:
        return obj.client.nom_complet or getattr(obj.client, 'email', '') or f"Client #{obj.client.id}"
    def get_date_etablissement(self, obj):
        # Date à laquelle le devis a été verrouillé/généré ; fallback sur la dernière mise à jour.
        return obj.date_mise_a_jour


class DevisCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Devis
        fields = [
            'demande', 'article_demande', 'produit', 'quantite',
            'prix_unitaire', 'frais_transport', 'commission', 'nom_destinataire',
        ]

    def create(self, validated_data):
        validated_data['gestionnaire'] = self.context['request'].user
        return super().create(validated_data)
from rest_framework import serializers
from .models import Commande
from devis.models import Devis


class LigneDevisCommandeSerializer(serializers.ModelSerializer):
    class Meta:
        model = Devis
        fields = [
            'id', 'produit', 'quantite', 'prix_unitaire', 'frais_transport',
            'prix_total', 'nom_destinataire', 'fichier_pdf',
        ]


class CommandeSerializer(serializers.ModelSerializer):
    statut_libelle = serializers.CharField(source='get_statut_display', read_only=True)
    moyen_transport_libelle = serializers.CharField(source='get_moyen_transport_display', read_only=True, default=None)
    client_nom = serializers.CharField(source='client.nom_complet', read_only=True)
    nombre_articles = serializers.SerializerMethodField()
    produit_principal = serializers.SerializerMethodField()

    class Meta:
        model = Commande
        fields = [
            'id', 'reference', 'client', 'client_nom', 'gestionnaire', 'demande',
            'montant_total', 'poids_total', 'moyen_transport', 'moyen_transport_libelle',
            'duree_estimee_jours', 'statut', 'statut_libelle', 'nombre_articles',
            'produit_principal', 'date_creation', 'date_mise_a_jour',
        ]
        read_only_fields = ['reference', 'client', 'demande', 'montant_total']

    def get_nombre_articles(self, obj) -> int:
        return obj.demande.devis.count()

    def get_produit_principal(self, obj) -> str:
        premiere = obj.demande.devis.first()
        return premiere.produit if premiere else ''


class CommandeDetailSerializer(CommandeSerializer):
    lignes = serializers.SerializerMethodField()
    fichier_pdf = serializers.SerializerMethodField()
    nom_destinataire = serializers.SerializerMethodField()
    transit_id = serializers.SerializerMethodField()

    class Meta(CommandeSerializer.Meta):
        fields = CommandeSerializer.Meta.fields + ['lignes', 'fichier_pdf', 'nom_destinataire', 'transit_id']

    def get_lignes(self, obj):
        return LigneDevisCommandeSerializer(obj.demande.devis.all(), many=True).data

    def get_fichier_pdf(self, obj) -> str:
        premiere = obj.demande.devis.first()
        return premiere.fichier_pdf if premiere else ''

    def get_nom_destinataire(self, obj):
        premiere = obj.demande.devis.first()
        return premiere.nom_destinataire if premiere else None

    def get_transit_id(self, obj):
        return obj.transit.id if hasattr(obj, 'transit') else None


class CommandeTransportUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Commande
        fields = ['moyen_transport', 'duree_estimee_jours', 'poids_total']
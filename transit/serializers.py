from rest_framework import serializers
from .models import Transit, MouvementTransit


class MouvementTransitSerializer(serializers.ModelSerializer):
    class Meta:
        model = MouvementTransit
        fields = ['id', 'lieu', 'description', 'date_evenement']


class MouvementTransitCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = MouvementTransit
        fields = ['lieu', 'description']


class TransitSerializer(serializers.ModelSerializer):
    statut_transit_libelle = serializers.CharField(source='get_statut_transit_display', read_only=True)
    moyen_transport = serializers.CharField(source='commande.moyen_transport', read_only=True)
    moyen_transport_libelle = serializers.CharField(source='commande.get_moyen_transport_display', read_only=True)
    client_nom = serializers.CharField(source='commande.client.nom_complet', read_only=True)
    commande_reference = serializers.CharField(source='commande.reference', read_only=True)
    commande_id = serializers.IntegerField(source='commande.id', read_only=True)
    poids_total = serializers.FloatField(source='commande.poids_total', read_only=True)
    mouvements = MouvementTransitSerializer(many=True, read_only=True)
    progression_pourcentage = serializers.SerializerMethodField()
    etapes = serializers.SerializerMethodField()

    class Meta:
        model = Transit
        fields = [
            'id', 'reference', 'commande_id', 'commande_reference', 'client_nom',
            'moyen_transport', 'moyen_transport_libelle', 'poids_total',
            'transporteur', 'numero_suivi', 'lien_suivi_externe', 'document_url',
            'lieu_depart', 'lieu_depart_detail', 'lieu_arrivee', 'lieu_arrivee_detail',
            'date_depart', 'date_arrivee_estimee',
            'statut_transit', 'statut_transit_libelle',
            'details_specifiques', 'progression_pourcentage', 'etapes', 'mouvements',
            'date_creation', 'date_mise_a_jour',
        ]

    def get_progression_pourcentage(self, obj) -> int:
        ordre = [
            Transit.StatutTransit.EN_PREPARATION, Transit.StatutTransit.EN_TRANSIT,
            Transit.StatutTransit.ARRIVE, Transit.StatutTransit.DISPONIBLE,
        ]
        if obj.statut_transit == Transit.StatutTransit.DISPONIBLE:
            return 100
        if obj.date_depart and obj.date_arrivee_estimee:
            from django.utils import timezone as tz
            today = tz.now().date()
            total = (obj.date_arrivee_estimee - obj.date_depart).days
            ecoule = (today - obj.date_depart).days
            if total > 0:
                return max(0, min(100, round(ecoule / total * 100)))
        index = ordre.index(obj.statut_transit) if obj.statut_transit in ordre else 0
        return round(index / (len(ordre) - 1) * 100)

    def get_etapes(self, obj):
        mapping = [
            (Transit.StatutTransit.EN_PREPARATION, 'En préparation', obj.date_en_preparation),
            (Transit.StatutTransit.EN_TRANSIT, 'En transit', obj.date_en_transit),
            (Transit.StatutTransit.ARRIVE, 'Arrivé', obj.date_arrive),
            (Transit.StatutTransit.DISPONIBLE, 'Disponible', obj.date_disponible),
        ]
        ordre_valeurs = [m[0] for m in mapping]
        index_actuel = ordre_valeurs.index(obj.statut_transit) if obj.statut_transit in ordre_valeurs else 0
        return [
            {
                'valeur': valeur, 'libelle': libelle, 'date': date,
                'terminee': i <= index_actuel, 'active': i == index_actuel,
            }
            for i, (valeur, libelle, date) in enumerate(mapping)
        ]


class TransitUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Transit
        fields = [
            'transporteur', 'numero_suivi', 'lien_suivi_externe', 'document_url',
            'lieu_depart', 'lieu_depart_detail', 'lieu_arrivee', 'lieu_arrivee_detail',
            'date_depart', 'date_arrivee_estimee', 'details_specifiques',
        ]
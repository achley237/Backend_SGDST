from rest_framework import serializers


class RapportStatsSerializer(serializers.Serializer):
    """
    Statistiques agrégées sur une période donnée, utilisées à la fois par
    l'écran Rapports et par l'export PDF (une seule source de vérité).
    """
    date_debut = serializers.DateField(help_text="Borne de début de la période (incluse).")
    date_fin = serializers.DateField(help_text="Borne de fin de la période (incluse).")

    demandes_recues = serializers.IntegerField(
        help_text="Nombre de demandes clients créées sur la période (boîte de messagerie partagée)."
    )
    devis_transmis = serializers.IntegerField(
        help_text="Lignes de devis transmises, acceptées ou refusées sur la période."
    )
    taux_conversion_devis = serializers.FloatField(
        help_text="Pourcentage de devis transmis ayant abouti à une acceptation."
    )
    commandes_confirmees = serializers.IntegerField()
    commandes_livrees = serializers.IntegerField()
    commandes_annulees = serializers.IntegerField()
    chiffre_affaires = serializers.FloatField(
        help_text="Somme des montants des commandes livrées sur la période (FCFA)."
    )
    delai_moyen_transit_jours = serializers.FloatField(
        allow_null=True,
        help_text="Délai moyen entre la création de la commande et la mise à disposition du colis, en jours."
    )

    repartition_statuts_commande = serializers.DictField(
        child=serializers.IntegerField(),
        help_text="Nombre de commandes par statut, sur la période."
    )
    repartition_moyen_transport = serializers.DictField(
        child=serializers.IntegerField(),
        help_text="Nombre de commandes par moyen de transport, sur la période."
    )

    evolution_labels = serializers.ListField(
        child=serializers.CharField(), help_text="Étiquettes (jours) de la série d'évolution."
    )
    evolution_commandes = serializers.ListField(
        child=serializers.IntegerField(), help_text="Nombre de commandes créées, par jour."
    )
    evolution_ca = serializers.ListField(
        child=serializers.FloatField(), help_text="Chiffre d'affaires des commandes créées, par jour."
    )
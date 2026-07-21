from rest_framework import serializers
from .models import Conversation, Demande, ArticleDemande, Message, Notification


class ArticleDemandeSerializer(serializers.ModelSerializer):
    class Meta:
        model = ArticleDemande
        fields = ['id', 'nom_article', 'quantite', 'description', 'couleur']


class DemandeSerializer(serializers.ModelSerializer):
    articles = ArticleDemandeSerializer(many=True, read_only=True)
    statut_libelle = serializers.CharField(source='get_statut_display', read_only=True)
    nombre_articles = serializers.IntegerField(source='articles.count', read_only=True)

    class Meta:
        model = Demande
        fields = [
            'id', 'conversation', 'client', 'statut', 'statut_libelle',
            'modifiable', 'nombre_articles', 'articles', 'date_creation', 'date_maj',
        ]
        read_only_fields = ['client', 'statut']


class DemandeCreateSerializer(serializers.ModelSerializer):
    """
    Le client crée une demande avec un ou plusieurs articles en une seule requête.
    Payload attendu :
    {
      "articles": [
        {"nom_article": "T-shirt", "quantite": 50, "description": "...", "couleur": "Rouge"},
        {"nom_article": "Casquette", "quantite": 20, "description": "...", "couleur": "Noir"}
      ]
    }
    """
    articles = ArticleDemandeSerializer(many=True)

    class Meta:
        model = Demande
        fields = ['articles']

    def validate_articles(self, value):
        if not value:
            raise serializers.ValidationError("Ajoutez au moins un article à votre demande.")
        return value

    def create(self, validated_data):
        articles_data = validated_data.pop('articles')
        request = self.context['request']
        client = request.user
        conversation, _ = Conversation.objects.get_or_create(client=client)

        demande = Demande.objects.create(conversation=conversation, client=client)
        for article in articles_data:
            ArticleDemande.objects.create(demande=demande, **article)

        conversation.save(update_fields=['derniere_activite'])
        return demande


class DemandeUpdateSerializer(serializers.ModelSerializer):
    """
    Mise à jour des articles d'une demande encore modifiable (statut EN_ATTENTE).
    Remplace intégralement la liste des articles fournie.
    """
    articles = ArticleDemandeSerializer(many=True)

    class Meta:
        model = Demande
        fields = ['articles']

    def update(self, instance, validated_data):
        if not instance.modifiable:
            raise serializers.ValidationError(
                "Cette demande n'est plus modifiable (un devis a déjà été transmis)."
            )
        articles_data = validated_data.pop('articles')
        instance.articles.all().delete()
        for article in articles_data:
            ArticleDemande.objects.create(demande=instance, **article)
        instance.save(update_fields=['date_maj'])
        return instance


class MessageSerializer(serializers.ModelSerializer):
    auteur_nom = serializers.CharField(source='auteur.nom_complet', read_only=True)
    auteur_role = serializers.CharField(source='auteur.role', read_only=True)
    demande_detail = DemandeSerializer(source='demande', read_only=True)

    class Meta:
        model = Message
        fields = [
            'id', 'conversation', 'auteur', 'auteur_nom', 'auteur_role',
            'type', 'contenu', 'fichier_url', 'demande', 'demande_detail',
            'date_envoi', 'lu',
        ]
        read_only_fields = ['auteur']


class MessageCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Message
        fields = ['conversation', 'type', 'contenu', 'fichier_url']

    def create(self, validated_data):
        validated_data['auteur'] = self.context['request'].user
        message = super().create(validated_data)
        message.conversation.save(update_fields=['derniere_activite'])
        return message


class ConversationSerializer(serializers.ModelSerializer):
    client_nom = serializers.CharField(source='client.nom_complet', read_only=True)
    dernier_message = serializers.SerializerMethodField()
    messages_non_lus = serializers.SerializerMethodField()

    class Meta:
        model = Conversation
        fields = [
            'id', 'client', 'client_nom', 'date_creation',
            'derniere_activite', 'dernier_message', 'messages_non_lus',
        ]

    def get_dernier_message(self, obj) -> str | None:
        dernier = obj.messages.order_by('-date_envoi').first()
        return dernier.contenu if dernier else None

    def get_messages_non_lus(self, obj) -> int:
        request = self.context.get('request')
        if not request or not request.user.is_authenticated:
            return 0

        qs = obj.messages.filter(lu=False)

        if request.user.role == 'client':
            qs = qs.exclude(auteur__role='client')
        else:
            qs = qs.filter(auteur__role='client')

        return qs.count()

class NotificationSerializer(serializers.ModelSerializer):
    type_libelle = serializers.CharField(source='get_type_display', read_only=True)

    class Meta:
        model = Notification
        fields = ['id', 'type', 'type_libelle', 'texte', 'conversation', 'lu', 'date_creation']
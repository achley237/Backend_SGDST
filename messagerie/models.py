from django.conf import settings
from django.db import models


class Conversation(models.Model):
    """
    Une conversation par client. Aucun gestionnaire assigné : n'importe quel
    gestionnaire authentifié peut la consulter et y répondre (boîte partagée).
    """
    client = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='conversation',
        limit_choices_to={'role': 'client'},
    )
    date_creation = models.DateTimeField(auto_now_add=True)
    derniere_activite = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Conversation'
        verbose_name_plural = 'Conversations'
        ordering = ['-derniere_activite']

    def __str__(self):
        return f"Conversation avec {self.client.nom_complet}"


class Demande(models.Model):
    """
    Une demande = un groupe d'articles soumis par le client dans la messagerie.
    Reste modifiable (articles) tant qu'aucune ligne de devis n'a été transmise.
    """

    class Statut(models.TextChoices):
        EN_ATTENTE   = 'en_attente',   'En attente'
        DEVIS_ENVOYE = 'devis_envoye', 'Devis envoyé'
        VALIDEE      = 'validee',      'Validée'
        REFUSEE      = 'refusee',      'Refusée'
        TERMINEE     = 'terminee',     'Terminée'

    conversation = models.ForeignKey(
        Conversation, on_delete=models.CASCADE, related_name='demandes'
    )
    client = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='demandes',
        limit_choices_to={'role': 'client'},
    )
    statut = models.CharField(max_length=20, choices=Statut.choices, default=Statut.EN_ATTENTE)

    date_creation = models.DateTimeField(auto_now_add=True)
    date_maj = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Demande'
        verbose_name_plural = 'Demandes'
        ordering = ['-date_creation']

    @property
    def modifiable(self) -> bool:
        """Le client peut encore modifier ses articles tant qu'aucun devis n'a été transmis."""
        return self.statut == self.Statut.EN_ATTENTE

    def __str__(self):
        return f"Demande #{self.pk} — {self.client.nom_complet} [{self.statut}]"


class ArticleDemande(models.Model):
    """Une ligne d'article dans le formulaire multi-articles d'une demande."""

    demande = models.ForeignKey(
        Demande, on_delete=models.CASCADE, related_name='articles'
    )
    nom_article = models.CharField(max_length=255)
    quantite = models.PositiveIntegerField(default=1)
    description = models.TextField(blank=True, default='')
    couleur = models.CharField(max_length=100, blank=True, default='')

    date_creation = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Article de demande'
        verbose_name_plural = 'Articles de demande'
        ordering = ['id']

    def __str__(self):
        return f"{self.nom_article} x{self.quantite}"


class Message(models.Model):
    """Un message dans la messagerie type WhatsApp entre client et gestionnaire(s)."""

    class Type(models.TextChoices):
        TEXTE   = 'texte',   'Texte'
        IMAGE   = 'image',   'Image'
        FICHIER = 'fichier', 'Fichier'
        DEMANDE = 'demande', 'Demande'
        DEVIS   = 'devis',   'Devis'

    conversation = models.ForeignKey(
        Conversation, on_delete=models.CASCADE, related_name='messages'
    )
    auteur = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='messages_envoyes'
    )
    type = models.CharField(max_length=20, choices=Type.choices, default=Type.TEXTE)
    contenu = models.TextField(blank=True, default='')
    fichier_url = models.CharField(max_length=500, blank=True, default='')

    demande = models.ForeignKey(
        Demande, on_delete=models.SET_NULL, null=True, blank=True, related_name='messages'
    )

    date_envoi = models.DateTimeField(auto_now_add=True)
    lu = models.BooleanField(default=False)

    class Meta:
        verbose_name = 'Message'
        verbose_name_plural = 'Messages'
        ordering = ['date_envoi']

    def __str__(self):
        return f"[{self.type}] {self.auteur.nom_complet} — {self.date_envoi:%d/%m %H:%M}"


class Notification(models.Model):
    """Notification poussée à un utilisateur (client ou gestionnaire)."""

    class Type(models.TextChoices):
        NOUVELLE_DEMANDE = 'nouvelle_demande', 'Nouvelle demande'
        NOUVEAU_MESSAGE  = 'nouveau_message',  'Nouveau message'
        DEVIS_RECU       = 'devis_recu',       'Devis reçu'
        DEVIS_VALIDE     = 'devis_valide',     'Devis validé'

    destinataire = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='notifications'
    )
    type = models.CharField(max_length=30, choices=Type.choices)
    texte = models.CharField(max_length=255)
    conversation = models.ForeignKey(
        Conversation, on_delete=models.CASCADE, null=True, blank=True, related_name='notifications'
    )
    lu = models.BooleanField(default=False)
    date_creation = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Notification'
        verbose_name_plural = 'Notifications'
        ordering = ['-date_creation']

    def __str__(self):
        return f"{self.get_type_display()} → {self.destinataire.nom_complet}"
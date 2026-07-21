from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.db import models
from devis.models import Devis
from django.conf import settings
import uuid


def generer_reference():
    from django.utils import timezone
    annee = timezone.now().year
    uid   = str(uuid.uuid4()).upper()[:4]
    return f"CMD-{annee}-{uid}"


class Commande(models.Model):
    """
    Créée automatiquement quand le client valide l'ensemble des lignes de
    devis d'une Demande (voir devis/services.py : valider_devis()).
    Une Commande regroupe donc TOUTES les lignes Devis de la demande —
    d'où le lien vers `demande` plutôt que vers un Devis unique.
    """

    class Statut(models.TextChoices):
        EN_ATTENTE = 'en_attente', 'En attente'
        CONFIRMEE  = 'confirmee',  'Confirmée'
        PAYEE      = 'payee',      'Payée'
        EXPEDIEE   = 'expediee',   'Expédiée'
        LIVREE     = 'livree',     'Livrée'
        ANNULEE    = 'annulee',    'Annulée'

    client = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='commandes_client',
        limit_choices_to={'role': 'client'},
    )
    gestionnaire = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name='commandes_gestionnaire',
        limit_choices_to={'role': 'gestionnaire'},
    )
    demande = models.OneToOneField(
        'messagerie.Demande',
        on_delete=models.PROTECT,
        related_name='commande',
        help_text="Demande dont toutes les lignes de devis ont été validées.",
    )

    reference     = models.CharField(max_length=50, unique=True, default=generer_reference)
    montant_total = models.FloatField(default=0.0)
    statut        = models.CharField(max_length=20, choices=Statut.choices, default=Statut.EN_ATTENTE)
    date_creation    = models.DateTimeField(auto_now_add=True)
    date_mise_a_jour = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name        = 'Commande'
        verbose_name_plural = 'Commandes'
        ordering            = ['-date_creation']

    def calculer_montant_total(self):
        """Somme des prix_total des lignes de devis de la demande (flux actuel : statut GENERE)."""
   
        total = sum(
        float(d.prix_total)
        for d in self.demande.devis.filter(statut__in=[Devis.Statut.GENERE, Devis.Statut.ACCEPTE])
        )
        self.montant_total = total
        return total
        
    def confirmer(self):
        if self.statut == self.Statut.EN_ATTENTE:
            self.statut = self.Statut.CONFIRMEE
            self.save(update_fields=['statut', 'date_mise_a_jour'])

    def payer(self):
        if self.statut == self.Statut.CONFIRMEE:
            self.statut = self.Statut.PAYEE
            self.save(update_fields=['statut', 'date_mise_a_jour'])

    def expedier(self):
        if self.statut == self.Statut.PAYEE:
            self.statut = self.Statut.EXPEDIEE
            self.save(update_fields=['statut', 'date_mise_a_jour'])

    def livrer(self):
        if self.statut == self.Statut.EXPEDIEE:
            self.statut = self.Statut.LIVREE
            self.save(update_fields=['statut', 'date_mise_a_jour'])

    def annuler(self):
        if self.statut in (self.Statut.EN_ATTENTE, self.Statut.CONFIRMEE):
            self.statut = self.Statut.ANNULEE
            self.save(update_fields=['statut', 'date_mise_a_jour'])

    def __str__(self):
        return f"{self.reference} [{self.statut}]"
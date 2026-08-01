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
    class Statut(models.TextChoices):
        CONFIRMEE = 'confirmee', 'Confirmée'
        EXPEDIEE  = 'expediee', 'Expédiée'
        LIVREE    = 'livree', 'Livrée'
        ANNULEE   = 'annulee', 'Annulée'

    # Ordre de progression — sert à interdire tout retour en arrière (ANNULEE est hors cycle).
    ORDRE_STATUTS = [Statut.CONFIRMEE, Statut.EXPEDIEE, Statut.LIVREE]

    class MoyenTransport(models.TextChoices):
        MARITIME = 'maritime', 'Maritime'
        AERIEN   = 'aerien',   'Aérien'
        ROUTIER  = 'routier',  'Routier'
        EXPRESS  = 'express',  'Express'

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
    statut        = models.CharField(max_length=20, choices=Statut.choices, default=Statut.CONFIRMEE)

    poids_total = models.FloatField(
        blank=True, null=True,
        help_text="Poids total de la commande (kg), renseigné par le gestionnaire.",
    )
    moyen_transport = models.CharField(
        max_length=20, choices=MoyenTransport.choices, blank=True, null=True,
    )
    duree_estimee_jours = models.PositiveIntegerField(
        blank=True, null=True,
        help_text="Délai approximatif d'acheminement, en jours.",
    )

    date_creation    = models.DateTimeField(auto_now_add=True)
    date_mise_a_jour = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name        = 'Commande'
        verbose_name_plural = 'Commandes'
        ordering            = ['-date_creation']

    def calculer_montant_total(self):
        total = sum(
            float(d.prix_total)
            for d in self.demande.devis.filter(statut__in=[Devis.Statut.GENERE, Devis.Statut.ACCEPTE])
        )
        self.montant_total = total
        return total

    def annuler(self):
        if self.statut not in (self.Statut.LIVREE, self.Statut.ANNULEE):
            self.statut = self.Statut.ANNULEE
            self.save(update_fields=['statut', 'date_mise_a_jour'])

    def __str__(self):
        return f"{self.reference} [{self.statut}]"
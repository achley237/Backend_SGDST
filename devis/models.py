from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.db import models
from django.conf import settings
import uuid

class Devis(models.Model):

    class Statut(models.TextChoices):
        BROUILLON = 'brouillon', 'Brouillon (en saisie)'
        CREE      = 'cree',      'Créé'
        GENERE    = 'genere',    'Généré (PDF disponible)'
        TRANSMIS  = 'transmis',  'Transmis au client'
        ACCEPTE   = 'accepte',   'Accepté'
        REFUSE    = 'refuse',    'Refusé'
 
    client = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='devis_client',
        limit_choices_to={'role': 'client'},
    )
    gestionnaire = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name='devis_gestionnaire',
        limit_choices_to={'role': 'gestionnaire'},
    )
 
    produit         = models.CharField(max_length=255)
    quantite        = models.PositiveIntegerField()
    prix_unitaire   = models.DecimalField(max_digits=12, decimal_places=2)
    frais_transport = models.FloatField(default=0.0)
    commission      = models.FloatField(default=0.0, help_text="Non visible côté client")
    prix_total      = models.DecimalField(max_digits=12, decimal_places=2, default=0)
 
    statut      = models.CharField(max_length=20, choices=Statut.choices, default=Statut.BROUILLON)
    fichier_pdf = models.CharField(max_length=255, blank=True, default='', help_text="URL Cloudinary du PDF")
 
    date_creation    = models.DateTimeField(auto_now_add=True)
    date_mise_a_jour = models.DateTimeField(auto_now=True)
 
    class Meta:
        verbose_name        = 'Devis'
        verbose_name_plural = 'Devis'
        ordering            = ['-date_creation']
 
    def calculer_total(self) -> float:
        sous_total     = self.quantite * float(self.prix_unitaire)
        self.prix_total = round(sous_total + self.frais_transport + self.commission, 2)
        return float(self.prix_total)
 
    def save(self, *args, **kwargs):
        self.calculer_total()
        super().save(*args, **kwargs)
 
    def __str__(self):
        return f"Devis #{self.pk} — {self.produit} [{self.statut}]"

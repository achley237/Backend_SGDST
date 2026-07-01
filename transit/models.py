from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.db import models
from django.conf import settings
import uuid

class Transit(models.Model):
 
    class Statut(models.TextChoices):
        INITIALISE  = 'initialise',  'Initialisé'
        EN_COURS    = 'en_cours',    'En cours'
        EN_DEDOUANE = 'en_dedouane', 'En dédouanement'
        DEDOUANE    = 'dedouane',    'Dédouané'
        LIVRE       = 'livre',       'Livré'
 
    commande = models.OneToOneField(
        'commandes.Commande',
        on_delete=models.PROTECT,
        related_name='transit',
    )
 
    transporteur         = models.CharField(max_length=150)
    num_suivi            = models.CharField(max_length=100, unique=True)
    lieu_depart          = models.CharField(max_length=150)
    lieu_arrivee         = models.CharField(max_length=150)
    date_depart          = models.DateField(null=True, blank=True)
    date_arrivee_estimee = models.DateField(null=True, blank=True)
 
    statut           = models.CharField(max_length=20, choices=Statut.choices, default=Statut.INITIALISE)
    date_creation    = models.DateTimeField(auto_now_add=True)
    date_mise_a_jour = models.DateTimeField(auto_now=True)
 
    class Meta:
        verbose_name        = 'Transit'
        verbose_name_plural = 'Transits'
        ordering            = ['-date_creation']
 
    def partir(self):
        if self.statut == self.Statut.INITIALISE:
            self.statut = self.Statut.EN_COURS
            self.save(update_fields=['statut', 'date_mise_a_jour'])
 
    def arriver(self):
        if self.statut == self.Statut.EN_COURS:
            self.statut = self.Statut.EN_DEDOUANE
            self.save(update_fields=['statut', 'date_mise_a_jour'])
 
    def dedouaner(self):
        if self.statut == self.Statut.EN_DEDOUANE:
            self.statut = self.Statut.DEDOUANE
            self.save(update_fields=['statut', 'date_mise_a_jour'])
 
    def livrer(self):
        if self.statut == self.Statut.DEDOUANE:
            self.statut = self.Statut.LIVRE
            self.save(update_fields=['statut', 'date_mise_a_jour'])
 
    def reprendre(self):
        if self.statut == self.Statut.EN_DEDOUANE:
            self.statut = self.Statut.EN_COURS
            self.save(update_fields=['statut', 'date_mise_a_jour'])
 
    def get_historique(self):
        return self.mouvements.order_by('date_mvt')
 
    def __str__(self):
        return f"Transit #{self.pk} — {self.num_suivi} [{self.statut}]"
 
 
class MouvementTransit(models.Model):
    """
    Checkpoint géographique / logistique pour le suivi temps réel.
    Un transit comprend 1..* mouvements.
    """
    transit     = models.ForeignKey(Transit, on_delete=models.CASCADE, related_name='mouvements')
    lieu        = models.CharField(max_length=200)
    description = models.TextField(blank=True, default='')
    date_mvt    = models.DateTimeField(auto_now_add=True)
 
    class Meta:
        verbose_name        = 'Mouvement Transit'
        verbose_name_plural = 'Mouvements Transit'
        ordering            = ['date_mvt']
 
    def __str__(self):
        return f"[{self.date_mvt:%d/%m/%Y %H:%M}] {self.lieu}"
 
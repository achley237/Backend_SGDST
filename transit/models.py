import uuid
from django.db import models
from django.utils import timezone


def generer_reference_transit():
    annee = timezone.now().year
    uid = str(uuid.uuid4()).upper()[:4]
    return f"TRS-{annee}-{uid}"


class Transit(models.Model):
    class StatutTransit(models.TextChoices):
        EN_PREPARATION = 'en_preparation', 'En préparation'
        EN_TRANSIT      = 'en_transit', 'En transit'
        ARRIVE          = 'arrive', 'Arrivé'
        DISPONIBLE      = 'disponible', 'Disponible'

    commande = models.OneToOneField(
        'commandes.Commande', on_delete=models.CASCADE, related_name='transit',
    )
    reference = models.CharField(max_length=50, unique=True, default=generer_reference_transit)

    transporteur = models.CharField(max_length=255, blank=True, default='')
    numero_suivi = models.CharField(max_length=100, blank=True, default='')
    lien_suivi_externe = models.URLField(blank=True, default='')
    document_url = models.CharField(max_length=500, blank=True, default='')

    lieu_depart = models.CharField(max_length=255, blank=True, default='')
    lieu_depart_detail = models.CharField(max_length=255, blank=True, default='')
    lieu_arrivee = models.CharField(max_length=255, blank=True, default='')
    lieu_arrivee_detail = models.CharField(max_length=255, blank=True, default='')

    date_depart = models.DateField(null=True, blank=True)
    date_arrivee_estimee = models.DateField(null=True, blank=True)

    statut_transit = models.CharField(
        max_length=20, choices=StatutTransit.choices, default=StatutTransit.EN_PREPARATION,
    )

    date_en_preparation = models.DateTimeField(null=True, blank=True)
    date_en_transit      = models.DateTimeField(null=True, blank=True)
    date_arrive           = models.DateTimeField(null=True, blank=True)
    date_disponible       = models.DateTimeField(null=True, blank=True)

    details_specifiques = models.JSONField(default=dict, blank=True)

    date_creation    = models.DateTimeField(auto_now_add=True)
    date_mise_a_jour = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name        = 'Transit'
        verbose_name_plural = 'Transits'
        ordering             = ['-date_creation']

    def __str__(self):
        return f"{self.reference} [{self.statut_transit}]"


class MouvementTransit(models.Model):
    """Historique libre : 'Colis dédouané', 'Arrivé au port', etc. — saisi par le gestionnaire."""
    transit = models.ForeignKey(Transit, on_delete=models.CASCADE, related_name='mouvements')
    lieu = models.CharField(max_length=255, blank=True, default='')
    description = models.CharField(max_length=500)
    date_evenement = models.DateTimeField(default=timezone.now)
    date_creation = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name        = 'Mouvement de transit'
        verbose_name_plural = 'Mouvements de transit'
        ordering             = ['-date_evenement']

    def __str__(self):
        return f"{self.description} ({self.date_evenement:%d/%m/%Y})"
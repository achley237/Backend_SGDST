# from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
# from django.db import models
# from django.conf import settings
# import uuid

# class Document(models.Model):
 
#     class TypeDoc(models.TextChoices):
#         FACTURE      = 'facture',      'Facture'
#         GARANTIE     = 'garantie',     'Garantie'
#         DEVIS        = 'devis',        'Devis'
#         BON_COMMANDE = 'bon_commande', 'Bon de commande'
#         AUTRE        = 'autre',        'Autre'
 
#     class Statut(models.TextChoices):
#         EN_ATTENTE = 'en_attente', 'En attente'
#         UPLOADE    = 'uploade',    'Uploadé'
#         VALIDE     = 'valide',     'Validé'
#         REJETE     = 'rejete',     'Rejeté'
#         ARCHIVE    = 'archive',    'Archivé'
 
#     commande = models.ForeignKey(
#         'commandes.Commande',
#         on_delete=models.CASCADE,
#         related_name='documents',
#     )
#     uploade_par = models.ForeignKey(
#         settings.AUTH_USER_MODEL,
#         on_delete=models.SET_NULL,
#         null=True,
#         related_name='documents_uploades',
#     )
 
#     type_doc       = models.CharField(max_length=20, choices=TypeDoc.choices, default=TypeDoc.AUTRE)
#     nom_fichier    = models.CharField(max_length=255)
#     url_cloudinary = models.CharField(max_length=500, blank=True, default='')
 
#     statut           = models.CharField(max_length=20, choices=Statut.choices, default=Statut.EN_ATTENTE)
#     date_upload      = models.DateTimeField(auto_now_add=True)
#     date_mise_a_jour = models.DateTimeField(auto_now=True)
 
#     class Meta:
#         verbose_name        = 'Document'
#         verbose_name_plural = 'Documents'
#         ordering            = ['-date_upload']
 
#     def uploader(self, url: str):
#         self.url_cloudinary = url
#         self.statut = self.Statut.UPLOADE
#         self.save(update_fields=['url_cloudinary', 'statut', 'date_mise_a_jour'])
 
#     def valider(self):
#         if self.statut == self.Statut.UPLOADE:
#             self.statut = self.Statut.VALIDE
#             self.save(update_fields=['statut', 'date_mise_a_jour'])
 
#     def rejeter(self):
#         if self.statut == self.Statut.UPLOADE:
#             self.statut = self.Statut.REJETE
#             self.save(update_fields=['statut', 'date_mise_a_jour'])
 
#     def archiver(self):
#         if self.statut == self.Statut.VALIDE:
#             self.statut = self.Statut.ARCHIVE
#             self.save(update_fields=['statut', 'date_mise_a_jour'])
 
#     def __str__(self):
#         return f"{self.get_type_doc_display()} — {self.nom_fichier} [{self.statut}]"
 
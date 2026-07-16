"""
Logique de décision du client sur un devis :
- ligne par ligne (accepter_ligne / refuser_ligne)
- ou globalement (valider_devis_globalement)

Dans les deux cas, dès que TOUTES les lignes transmises d'une Demande ont
reçu une décision (accepté ou refusé), on finalise :
  - au moins une ligne acceptée -> création de la Commande
  - aucune ligne acceptée       -> Demande passe à REFUSEE
"""
from django.db import transaction
from django.utils import timezone

from .models import Devis
from commandes.models import Commande
from messagerie.models import Demande, Notification


class DecisionInvalide(Exception):
    pass


def _verifier_proprietaire(ligne: Devis, client):
    if ligne.client_id != client.id:
        raise DecisionInvalide("Cette ligne de devis ne vous appartient pas.")


def _demande_entierement_decidee(demande: Demande) -> bool:
    """True si plus aucune ligne n'est en attente de décision (statut TRANSMIS)."""
    return not demande.devis.filter(statut=Devis.Statut.TRANSMIS).exists()


def _finaliser_si_complet(demande: Demande) -> None:
    if not _demande_entierement_decidee(demande):
        return  # il reste des lignes en attente

    lignes_acceptees = demande.devis.filter(statut=Devis.Statut.ACCEPTE)

    if lignes_acceptees.exists():
        demande.statut = Demande.Statut.VALIDEE
        demande.save(update_fields=['statut', 'date_maj'])

        if not hasattr(demande, 'commande'):
            commande = Commande(client=demande.client, demande=demande)
            commande.calculer_montant_total()
            commande.save()

            Notification.objects.create(
                destinataire=demande.client,
                type=Notification.Type.DEVIS_VALIDE,
                texte=f"Votre commande {commande.reference} a été créée.",
                conversation=demande.conversation,
            )
    else:
        demande.statut = Demande.Statut.REFUSEE
        demande.save(update_fields=['statut', 'date_maj'])


# ---------------------------------------------------------------------------
# Décision ligne par ligne
# ---------------------------------------------------------------------------
@transaction.atomic
def accepter_ligne(ligne: Devis, client) -> Devis:
    _verifier_proprietaire(ligne, client)
    if ligne.statut != Devis.Statut.TRANSMIS:
        raise DecisionInvalide("Cette ligne n'est pas en attente de décision.")
    ligne.statut = Devis.Statut.ACCEPTE
    ligne.save(update_fields=['statut', 'date_mise_a_jour'])
    _finaliser_si_complet(ligne.demande)
    return ligne


@transaction.atomic
def refuser_ligne(ligne: Devis, client) -> Devis:
    _verifier_proprietaire(ligne, client)
    if ligne.statut != Devis.Statut.TRANSMIS:
        raise DecisionInvalide("Cette ligne n'est pas en attente de décision.")
    ligne.statut = Devis.Statut.REFUSE
    ligne.save(update_fields=['statut', 'date_mise_a_jour'])
    _finaliser_si_complet(ligne.demande)
    return ligne


# ---------------------------------------------------------------------------
# Décision globale (toutes les lignes en attente d'une demande d'un coup)
# ---------------------------------------------------------------------------
@transaction.atomic
def valider_devis_globalement(demande: Demande, decision: str, client) -> Demande:
    if demande.client_id != client.id:
        raise DecisionInvalide("Cette demande ne vous appartient pas.")
    if decision not in ('accepter', 'refuser'):
        raise DecisionInvalide("Décision invalide : utiliser 'accepter' ou 'refuser'.")

    lignes = demande.devis.filter(statut=Devis.Statut.TRANSMIS)
    if not lignes.exists():
        raise DecisionInvalide("Aucune ligne en attente de décision pour cette demande.")

    nouveau_statut = Devis.Statut.ACCEPTE if decision == 'accepter' else Devis.Statut.REFUSE
    lignes.update(statut=nouveau_statut, date_mise_a_jour=timezone.now())

    _finaliser_si_complet(demande)
    return demande
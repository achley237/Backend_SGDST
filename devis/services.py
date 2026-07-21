"""
devis/services.py

Logique HÉRITÉE de décision du client sur un devis (ligne par ligne ou
globalement). Non utilisée par le flux actuel (négociation en chat +
génération manuelle par le gestionnaire), conservée pour compatibilité API.

La création de la Commande est déléguée à devis.pdf.creer_commande_depuis_devis
pour ne pas dupliquer la logique avec le flux principal.
"""
from django.db import transaction
from django.utils import timezone

from .models import Devis
from .pdf import creer_commande_depuis_devis
from messagerie.models import Demande


class DecisionInvalide(Exception):
    pass


def _verifier_proprietaire(ligne: Devis, client):
    if ligne.client_id != client.id:
        raise DecisionInvalide("Cette ligne de devis ne vous appartient pas.")


def _demande_entierement_decidee(demande: Demande) -> bool:
    return not demande.devis.filter(statut=Devis.Statut.TRANSMIS).exists()


def _finaliser_si_complet(demande: Demande) -> None:
    if not _demande_entierement_decidee(demande):
        return

    lignes_acceptees = demande.devis.filter(statut=Devis.Statut.ACCEPTE)

    if lignes_acceptees.exists():
        demande.statut = Demande.Statut.VALIDEE
        demande.save(update_fields=['statut', 'date_maj'])
        creer_commande_depuis_devis(demande)
    else:
        demande.statut = Demande.Statut.REFUSEE
        demande.save(update_fields=['statut', 'date_maj'])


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
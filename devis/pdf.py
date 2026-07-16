"""
devis/pdf.py

1) Génération du PDF récapitulatif d'un devis (generer_pdf_devis).
2) Logique de décision du client sur un devis :
   - ligne par ligne (accepter_ligne / refuser_ligne)
   - ou globalement (valider_devis_globalement)

Dans les deux cas, dès que TOUTES les lignes transmises d'une Demande ont
reçu une décision (accepté ou refusé), on finalise :
  - au moins une ligne acceptée -> création de la Commande
  - aucune ligne acceptée       -> Demande passe à REFUSEE

Génération PDF — nécessite : pip install reportlab
"""
import io

from django.db import transaction
from django.utils import timezone

from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet

from .models import Devis
from commandes.models import Commande
from messagerie.models import Demande, Notification


# ---------------------------------------------------------------------------
# Génération du PDF
# ---------------------------------------------------------------------------
def generer_pdf_devis(demande) -> io.BytesIO:
    """
    demande : instance de messagerie.models.Demande
    Retourne un buffer BytesIO prêt à être uploadé (ex: sur Cloudinary).
    """
    lignes = list(demande.devis.all())

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, topMargin=20 * mm, bottomMargin=20 * mm)
    styles = getSampleStyleSheet()
    elements = []

    elements.append(Paragraph("ALTIK CONSULTING GROUP — Devis", styles['Title']))
    elements.append(Spacer(1, 6))
    elements.append(Paragraph(f"Client : {demande.client.nom_complet}", styles['Normal']))
    elements.append(Paragraph(f"Demande #{demande.pk} — {demande.date_creation:%d/%m/%Y}", styles['Normal']))
    elements.append(Spacer(1, 12))

    data = [["Produit", "Qté", "PU (MAD)", "Transport", "Total ligne (MAD)"]]
    total_general = 0
    for ligne in lignes:
        data.append([
            ligne.produit,
            str(ligne.quantite),
            f"{ligne.prix_unitaire:.2f}",
            f"{ligne.frais_transport:.2f}",
            f"{ligne.prix_total:.2f}",
        ])
        total_general += float(ligne.prix_total)

    table = Table(data, colWidths=[70 * mm, 20 * mm, 30 * mm, 30 * mm, 35 * mm])
    table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1E3A8A')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#E5E7EB')),
        ('ALIGN', (1, 0), (-1, -1), 'CENTER'),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#F9FAFB')]),
    ]))
    elements.append(table)
    elements.append(Spacer(1, 12))
    elements.append(Paragraph(f"<b>Total général : {total_general:.2f} MAD</b>", styles['Normal']))

    doc.build(elements)
    buffer.seek(0)
    return buffer


# ---------------------------------------------------------------------------
# Décision du client sur un devis
# ---------------------------------------------------------------------------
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
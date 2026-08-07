"""
devis/pdf.py
"""
import io
import os

from django.db import transaction
from django.utils import timezone

from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib import colors
from reportlab.lib.enums import TA_RIGHT, TA_CENTER
from reportlab.platypus import (
    SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, Image, HRFlowable,
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle

from .models import Devis
from commandes.models import Commande
from messagerie.models import Demande, Notification

ROUGE_SKY = colors.HexColor('#E52322')
BLEU_SKY  = colors.HexColor('#1B75BB')
GRIS_TXT  = colors.HexColor('#374151')

STATIC_DIR   = os.path.join(os.path.dirname(__file__), 'static', 'devis')
ENTETE_PATH  = os.path.join(STATIC_DIR, 'entete_facture.png')
PIED_PATH    = os.path.join(STATIC_DIR, 'pied_page_facture.png')
CACHET_PATH  = os.path.join(STATIC_DIR, 'cachet_sky_bridge.png')


def generer_pdf_devis(demande) -> io.BytesIO:
    """
    demande : instance de messagerie.models.Demande
    Retourne un buffer BytesIO prêt à être uploadé (ex: sur Cloudinary).
    """
    lignes = list(demande.devis.all())

    premiere_ligne = lignes[0] if lignes else None
    nom_affiche = (
        premiere_ligne.nom_destinataire
        if premiere_ligne and getattr(premiere_ligne, 'nom_destinataire', None)
        else demande.client.nom_complet
    )

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer, pagesize=A4,
        topMargin=8 * mm, bottomMargin=8 * mm,
        leftMargin=16 * mm, rightMargin=16 * mm,
    )
    styles = getSampleStyleSheet()
    elements = []

    # ── En-tête : image complète (logo + bandeau bleu), pleine largeur ──

    largeur_utile = A4[0] - 32 * mm
    if os.path.exists(ENTETE_PATH):
            pass
    if os.path.exists(ENTETE_PATH):
        img_entete = Image(ENTETE_PATH)
        ratio = img_entete.imageHeight / img_entete.imageWidth
        img_entete.drawWidth = largeur_utile
        img_entete.drawHeight = largeur_utile * ratio
        elements.append(img_entete)
    elements.append(Spacer(1, 18))

    # ── Titre ──
    style_titre = ParagraphStyle(
        'Titre', parent=styles['Title'], alignment=TA_CENTER,
        fontSize=20, textColor=colors.HexColor('#111827'), spaceAfter=4,
    )
    elements.append(Paragraph("<u>FACTURE</u>", style_titre))
    elements.append(Spacer(1, 14))

    # ── Bloc date / référence, aligné à droite ──
    style_meta = ParagraphStyle('Meta', parent=styles['Normal'], alignment=TA_RIGHT, fontSize=11)
    elements.append(Paragraph(
        f"<b>Date :</b> <font color='#E52322'><b>{demande.date_creation:%d %B %Y}</b></font>", style_meta
    ))
    elements.append(Paragraph(
        f"<b>Facture N° :</b> <font color='#E52322'><b>{demande.pk:06d}</b></font>", style_meta
    ))
    elements.append(Spacer(1, 10))

    # ── Identité client ──
    style_champ = ParagraphStyle('Champ', parent=styles['Normal'], fontSize=11, spaceAfter=4)
    elements.append(Paragraph(f"<b>NOM :</b> {nom_affiche}", style_champ))
    contact = getattr(demande.client, 'telephone', '') or demande.client.email
    elements.append(Paragraph(f"<b>CONTACT :</b> {contact}", style_champ))
    elements.append(Spacer(1, 12))

    # ── Tableau des lignes ──
    data = [["DÉSIGNATION", "QTÉ", "PU (FCFA)", "TRANSPORT", "TOTAL (FCFA)"]]
    total_general = 0
    for ligne in lignes:
        data.append([
            ligne.produit,
            str(ligne.quantite),
            f"{float(ligne.prix_unitaire):,.0f}".replace(',', ' '),
            f"{ligne.frais_transport:,.0f}".replace(',', ' '),
            f"{float(ligne.prix_total):,.0f}".replace(',', ' '),
        ])
        total_general += float(ligne.prix_total)

    data.append(["TOTAL", "", "", "", f"{total_general:,.0f}".replace(',', ' ') + " FCFA"])

    table = Table(data, colWidths=[62 * mm, 16 * mm, 32 * mm, 30 * mm, 34 * mm])
    table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), BLEU_SKY),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 9.5),
        ('GRID', (0, 0), (-1, -2), 0.5, colors.HexColor('#E5E7EB')),
        ('ALIGN', (1, 0), (-1, -1), 'CENTER'),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('ROWBACKGROUNDS', (0, 1), (-1, -2), [colors.white, colors.HexColor('#F9FAFB')]),
        ('SPAN', (0, -1), (1, -1)),
        ('BACKGROUND', (0, -1), (-1, -1), ROUGE_SKY),
        ('TEXTCOLOR', (0, -1), (-1, -1), colors.white),
        ('FONTNAME', (0, -1), (-1, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, -1), (-1, -1), 11),
        ('TOPPADDING', (0, 0), (-1, -1), 7),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 7),
    ]))
    elements.append(table)
    elements.append(Spacer(1, 40))

    # ── Bloc signature : gauche vide (client), droite cachet SKY BRIDGE ──
    style_sign_label = ParagraphStyle('SignLabel', parent=styles['Normal'], fontSize=10.5, fontName='Helvetica-Bold')

    cachet_cell = [Paragraph("SKY BRIDGE", style_sign_label)]
    if os.path.exists(CACHET_PATH):
        cachet_cell.append(Spacer(1, 4))
        cachet_cell.append(Image(CACHET_PATH, width=32 * mm, height=32 * mm))

    signature_table = Table(
        [[Paragraph("SIGNATURE DU CLIENT :", style_sign_label), cachet_cell]],
        colWidths=[85 * mm, 75 * mm],
    )
    signature_table.setStyle(TableStyle([
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('ALIGN', (1, 0), (1, 0), 'RIGHT'),
    ]))
    elements.append(signature_table)
    elements.append(Spacer(1, 50))

    # ── Pied de page : image pleine largeur ──
    if os.path.exists(PIED_PATH):
        img_pied = Image(PIED_PATH)
        ratio = img_pied.imageHeight / img_pied.imageWidth
        img_pied.drawWidth = largeur_utile
        img_pied.drawHeight = largeur_utile * ratio
        elements.append(img_pied)

    doc.build(elements)
    buffer.seek(0)
    return buffer

def creer_commande_depuis_devis(demande) -> Commande:
    if hasattr(demande, 'commande'):
        return demande.commande

    commande = Commande(client=demande.client, demande=demande)
    commande.calculer_montant_total()
    commande.save()

    Notification.objects.create(
        destinataire=demande.client,
        type=Notification.Type.FACTURE_DISPONIBLE,
        texte=f"Votre facture pour la demande #{demande.id} est disponible. La commande {commande.reference} a été créée.",
        conversation=demande.conversation,
    )
    return commande

# ---------------------------------------------------------------------------
# Décision du client sur un devis — HÉRITÉ, non utilisé par le flux actuel
# ---------------------------------------------------------------------------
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
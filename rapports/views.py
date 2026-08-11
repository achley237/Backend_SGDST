from datetime import date, timedelta
from io import BytesIO

from django.db.models import Count, Sum
from django.db.models.functions import TruncDate
from django.http import FileResponse
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from drf_spectacular.utils import extend_schema, OpenApiParameter, OpenApiTypes

from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle

from commandes.models import Commande
from devis.models import Devis
from transit.models import Transit
from messagerie.models import Demande

from .serializers import RapportStatsSerializer


PARAM_DATE_DEBUT = OpenApiParameter(
    name='date_debut',
    type=OpenApiTypes.DATE,
    location=OpenApiParameter.QUERY,
    required=False,
    description="Date de début de la période (AAAA-MM-JJ). Par défaut : 30 jours avant aujourd'hui.",
)
PARAM_DATE_FIN = OpenApiParameter(
    name='date_fin',
    type=OpenApiTypes.DATE,
    location=OpenApiParameter.QUERY,
    required=False,
    description="Date de fin de la période (AAAA-MM-JJ). Par défaut : aujourd'hui.",
)


def _parse_date(value):
    if not value:
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        return None


def _calculer_stats(request):
    """
    Calcule les statistiques agrégées pour la période demandée, avec périmètre
    différent selon le rôle : un administrateur voit toute l'entreprise, un
    gestionnaire ne voit que les devis et commandes qu'il a lui-même traités.
    La messagerie restant une boîte partagée entre gestionnaires, le nombre de
    demandes reçues reste, lui, compté globalement quel que soit le rôle.
    """
    date_fin = _parse_date(request.query_params.get('date_fin')) or date.today()
    date_debut = _parse_date(request.query_params.get('date_debut')) or (date_fin - timedelta(days=30))

    user = request.user
    est_admin = getattr(user, 'role', None) == 'admin'

    commandes_qs = Commande.objects.filter(date_creation__date__range=(date_debut, date_fin))
    devis_qs = Devis.objects.filter(date_creation__date__range=(date_debut, date_fin))
    demandes_qs = Demande.objects.filter(date_creation__date__range=(date_debut, date_fin))

    if not est_admin:
        commandes_qs = commandes_qs.filter(gestionnaire=user)
        devis_qs = devis_qs.filter(gestionnaire=user)

    # ── Devis ──
    # Le workflow actuel ne fait jamais passer un devis par TRANSMIS/ACCEPTE/REFUSE :
    # côté frontend, un devis n'a en pratique que deux états visibles ("en attente"
    # et "généré"). On compte donc GENERE comme le signal qu'un devis a bien été
    # transmis au client, tout en gardant les anciens statuts pour les données
    # historiques qui les auraient utilisés.
    devis_transmis = devis_qs.filter(
        statut__in=[
            Devis.Statut.GENERE,
            Devis.Statut.TRANSMIS,
            Devis.Statut.ACCEPTE,
            Devis.Statut.REFUSE,
        ]
    ).count()
    devis_acceptes = devis_qs.filter(statut=Devis.Statut.ACCEPTE).count()
    taux_conversion = round((devis_acceptes / devis_transmis) * 100, 1) if devis_transmis else 0.0

    # ── Commandes ──
    commandes_confirmees = commandes_qs.filter(statut=Commande.Statut.CONFIRMEE).count()
    commandes_livrees = commandes_qs.filter(statut=Commande.Statut.LIVREE).count()
    commandes_annulees = commandes_qs.filter(statut=Commande.Statut.ANNULEE).count()
    chiffre_affaires = commandes_qs.filter(statut=Commande.Statut.LIVREE).aggregate(
        total=Sum('montant_total')
    )['total'] or 0.0

    repartition_statuts = {
        libelle: commandes_qs.filter(statut=cle).count()
        for cle, libelle in Commande.Statut.choices
    }
    repartition_transport = {
        libelle: commandes_qs.filter(moyen_transport=cle).count()
        for cle, libelle in Commande.MoyenTransport.choices
    }

    # ── Transit : délai moyen entre création de la commande et mise à disposition ──
    transit_qs = Transit.objects.filter(
        statut_transit=Transit.StatutTransit.DISPONIBLE,
        date_disponible__isnull=False,
        commande__date_creation__date__range=(date_debut, date_fin),
    ).select_related('commande')
    if not est_admin:
        transit_qs = transit_qs.filter(commande__gestionnaire=user)

    delais = [
        (t.date_disponible.date() - t.commande.date_creation.date()).days
        for t in transit_qs
    ]
    delais = [d for d in delais if d >= 0]
    delai_moyen = round(sum(delais) / len(delais), 1) if delais else None

    # ── Évolution quotidienne (commandes + CA) sur la période ──
    evolution_qs = (
        commandes_qs
        .annotate(jour=TruncDate('date_creation'))
        .values('jour')
        .annotate(nb=Count('id'), ca=Sum('montant_total'))
        .order_by('jour')
    )
    par_jour = {e['jour']: e for e in evolution_qs}

    evolution_labels, evolution_commandes, evolution_ca = [], [], []
    jour_courant = date_debut
    while jour_courant <= date_fin:
        entree = par_jour.get(jour_courant)
        evolution_labels.append(jour_courant.strftime('%d/%m'))
        evolution_commandes.append(entree['nb'] if entree else 0)
        evolution_ca.append(float(entree['ca'] or 0) if entree else 0.0)
        jour_courant += timedelta(days=1)

    return {
        'date_debut': date_debut,
        'date_fin': date_fin,
        'demandes_recues': demandes_qs.count(),
        'devis_transmis': devis_transmis,
        'taux_conversion_devis': taux_conversion,
        'commandes_confirmees': commandes_confirmees,
        'commandes_livrees': commandes_livrees,
        'commandes_annulees': commandes_annulees,
        'chiffre_affaires': float(chiffre_affaires),
        'delai_moyen_transit_jours': delai_moyen,
        'repartition_statuts_commande': repartition_statuts,
        'repartition_moyen_transport': repartition_transport,
        'evolution_labels': evolution_labels,
        'evolution_commandes': evolution_commandes,
        'evolution_ca': evolution_ca,
    }


class RapportStatsView(APIView):
    """
    Indicateurs clés et données de graphiques pour l'onglet Rapports
    (demandes, devis, commandes, chiffre d'affaires, transit).
    """
    permission_classes = [IsAuthenticated]

    @extend_schema(
        tags=['Rapports'],
        summary="Statistiques agrégées pour l'onglet Rapports",
        description=(
            "Renvoie les indicateurs clés (demandes, devis, commandes, chiffre d'affaires, "
            "délai moyen de transit) ainsi que les séries nécessaires aux graphiques, pour "
            "la période demandée. Un administrateur obtient les chiffres de toute "
            "l'entreprise ; un gestionnaire n'obtient que les devis et commandes qu'il a "
            "lui-même traités."
        ),
        parameters=[PARAM_DATE_DEBUT, PARAM_DATE_FIN],
        responses=RapportStatsSerializer,
    )
    def get(self, request):
        data = _calculer_stats(request)
        serializer = RapportStatsSerializer(data)
        return Response(serializer.data)


class RapportExportPdfView(APIView):
    """Export PDF du rapport, à partir des mêmes données que RapportStatsView."""
    permission_classes = [IsAuthenticated]

    @extend_schema(
        tags=['Rapports'],
        summary="Export PDF du rapport",
        description=(
            "Génère un document PDF récapitulant les mêmes indicateurs que "
            "GET /api/rapports/stats/, pour la période demandée."
        ),
        parameters=[PARAM_DATE_DEBUT, PARAM_DATE_FIN],
        responses={200: OpenApiTypes.BINARY},
    )
    def get(self, request):
        data = _calculer_stats(request)

        buffer = BytesIO()
        doc = SimpleDocTemplate(buffer, pagesize=A4, topMargin=20 * mm, bottomMargin=20 * mm)
        styles = getSampleStyleSheet()
        titre_style = ParagraphStyle('Titre', parent=styles['Title'], textColor=colors.HexColor('#0057E8'))
        soustitre_style = ParagraphStyle('SousTitre', parent=styles['Normal'], textColor=colors.HexColor('#6b7280'))

        elements = [
            Paragraph("SKY Bridge Logistics — Rapport d'activité", titre_style),
            Paragraph(f"Période du {data['date_debut']:%d/%m/%Y} au {data['date_fin']:%d/%m/%Y}", soustitre_style),
            Spacer(1, 16),
        ]

        kpi_rows = [
            ['Indicateur', 'Valeur'],
            ['Demandes reçues', data['demandes_recues']],
            ['Devis transmis', data['devis_transmis']],
            ['Taux de conversion des devis', f"{data['taux_conversion_devis']} %"],
            ['Commandes confirmées', data['commandes_confirmees']],
            ['Commandes livrées', data['commandes_livrees']],
            ['Commandes annulées', data['commandes_annulees']],
            ["Chiffre d'affaires livré", f"{data['chiffre_affaires']:.0f} FCFA"],
            [
                'Délai moyen de transit',
                f"{data['delai_moyen_transit_jours']} j" if data['delai_moyen_transit_jours'] is not None else '—',
            ],
        ]
        table = Table(kpi_rows, colWidths=[300, 150])
        table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#0057E8')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#E8ECF4')),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#F8FBFF')]),
            ('FONTSIZE', (0, 0), (-1, -1), 10),
            ('TOPPADDING', (0, 0), (-1, -1), 6),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
        ]))
        elements.append(table)
        elements.append(Spacer(1, 22))

        elements.append(Paragraph('Répartition des commandes par statut', styles['Heading3']))
        elements.append(Spacer(1, 6))
        rep_rows = [['Statut', 'Nombre']] + [[k, v] for k, v in data['repartition_statuts_commande'].items()]
        rep_table = Table(rep_rows, colWidths=[300, 150])
        rep_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#eaf1ff')),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#E8ECF4')),
            ('FONTSIZE', (0, 0), (-1, -1), 10),
            ('TOPPADDING', (0, 0), (-1, -1), 5),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
        ]))
        elements.append(rep_table)
        elements.append(Spacer(1, 22))

        elements.append(Paragraph('Répartition par moyen de transport', styles['Heading3']))
        elements.append(Spacer(1, 6))
        transport_rows = [['Moyen de transport', 'Nombre']] + [
            [k, v] for k, v in data['repartition_moyen_transport'].items()
        ]
        transport_table = Table(transport_rows, colWidths=[300, 150])
        transport_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#eaf1ff')),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#E8ECF4')),
            ('FONTSIZE', (0, 0), (-1, -1), 10),
            ('TOPPADDING', (0, 0), (-1, -1), 5),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
        ]))
        elements.append(transport_table)

        doc.build(elements)
        buffer.seek(0)

        filename = f"rapport_{data['date_debut']}_au_{data['date_fin']}.pdf"
        return FileResponse(buffer, as_attachment=True, filename=filename, content_type='application/pdf')
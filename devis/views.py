from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView
from django.db.models import Q
from django.db import transaction

import cloudinary.uploader

from drf_spectacular.utils import (
    extend_schema,
    extend_schema_view,
    OpenApiResponse,
    OpenApiParameter,
    OpenApiTypes,
)

from .models import Devis
from .serializers import DevisSerializer, DevisCreateSerializer
from .pdf import generer_pdf_devis
from .services import accepter_ligne, refuser_ligne, valider_devis_globalement, creer_commande_depuis_devis, DecisionInvalide
from messagerie.models import Demande, Message, Notification
from messagerie.permissions import EstClient, EstGestionnaireOuAdmin


@extend_schema_view(
    list=extend_schema(
        summary="Lister les lignes de devis",
        description=(
            "Client : retourne uniquement ses propres lignes de devis (commission masquée). "
            "Gestionnaire/Admin : retourne toutes les lignes, filtrables par demande via `demande`, "
            "par statut via `statut`, et recherchables via `q` (produit, nom/prénom client, numéro de demande)."
        ),
        tags=["Devis"],
        parameters=[
            OpenApiParameter(name='demande', type=OpenApiTypes.INT, location=OpenApiParameter.QUERY, required=False, description="ID de la demande."),
            OpenApiParameter(name='statut', type=OpenApiTypes.STR, location=OpenApiParameter.QUERY, required=False, description="Filtre par statut."),
            OpenApiParameter(name='q', type=OpenApiTypes.STR, location=OpenApiParameter.QUERY, required=False, description="Recherche libre."),
        ],
        responses={200: DevisSerializer(many=True)},
    ),
    retrieve=extend_schema(summary="Détail d'une ligne de devis", tags=["Devis"], responses={200: DevisSerializer}),
    create=extend_schema(
        summary="Créer une ligne de devis (gestionnaire)",
        description="Crée une ligne de devis pour un article d'une demande. Réservé aux gestionnaires/admins.",
        tags=["Devis"], request=DevisCreateSerializer, responses={201: DevisSerializer},
    ),
    update=extend_schema(summary="Modifier une ligne de devis (gestionnaire)", tags=["Devis"], responses={200: DevisSerializer}),
    partial_update=extend_schema(summary="Modifier partiellement une ligne de devis (gestionnaire)", tags=["Devis"], responses={200: DevisSerializer}),
    destroy=extend_schema(summary="Supprimer une ligne de devis", tags=["Devis"], responses={204: OpenApiResponse(description="Ligne de devis supprimée.")}),
)
class DevisViewSet(viewsets.ModelViewSet):
    """
    /api/devis/                     GET (liste) / POST (créer une ligne — gestionnaire)
    /api/devis/<id>/                GET / PATCH (gestionnaire, tant que non généré) / DELETE
    """
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        qs = Devis.objects.select_related(
            'demande', 'demande__conversation', 'client', 'gestionnaire', 'article_demande'
        )
        if user.role == 'client':
            qs = qs.filter(client=user)

        demande_id = self.request.query_params.get('demande')
        if demande_id:
            qs = qs.filter(demande_id=demande_id)

        statut = self.request.query_params.get('statut')
        if statut:
            qs = qs.filter(statut=statut)

        q = self.request.query_params.get('q', '').strip()
        if q:
            # ⚠️ Utilisateur (modèle custom) expose nom/prenom/email, PAS first_name/last_name.
            filtre = (
                Q(produit__icontains=q) |
                Q(nom_destinataire__icontains=q) |
                Q(client__nom__icontains=q) |
                Q(client__prenom__icontains=q) |
                Q(client__email__icontains=q)
            )
            if q.isdigit():
                filtre |= Q(demande_id=int(q))
            qs = qs.filter(filtre)

        return qs.order_by('-date_mise_a_jour')

    def get_serializer_class(self):
        return DevisCreateSerializer if self.request.method == 'POST' else DevisSerializer

    def get_permissions(self):
        if self.request.method in ('POST', 'PATCH', 'PUT'):
            return [IsAuthenticated(), EstGestionnaireOuAdmin()]
        return [IsAuthenticated()]

    def perform_update(self, serializer):
        instance = self.get_object()
        if instance.statut == Devis.Statut.GENERE:
            raise DecisionInvalide("Ce devis a déjà été généré et ne peut plus être modifié.")
        serializer.save()

    # NOTE : accepter/refuser restent disponibles côté API pour compatibilité, mais ne sont
    # plus utilisés par le flux actuel (négociation en chat + génération manuelle par le gestionnaire).
    @extend_schema(summary="Accepter une ligne de devis (client) — hérité, non utilisé par le flux actuel", tags=["Devis"], request=None, responses={200: OpenApiResponse(description="OK"), 400: OpenApiResponse(description="Décision invalide.")})
    @action(detail=True, methods=['post'], permission_classes=[IsAuthenticated, EstClient])
    def accepter(self, request, pk=None):
        ligne = get_object_or_404(Devis, pk=pk)
        try:
            ligne = accepter_ligne(ligne, request.user)
        except DecisionInvalide as e:
            return Response({"success": False, "message": str(e)}, status=status.HTTP_400_BAD_REQUEST)
        return Response({"success": True, "message": "Ligne acceptée.", "devis": DevisSerializer(ligne, context={'request': request}).data})

    @extend_schema(summary="Refuser une ligne de devis (client) — hérité, non utilisé par le flux actuel", tags=["Devis"], request=None, responses={200: OpenApiResponse(description="OK"), 400: OpenApiResponse(description="Décision invalide.")})
    @action(detail=True, methods=['post'], permission_classes=[IsAuthenticated, EstClient])
    def refuser(self, request, pk=None):
        ligne = get_object_or_404(Devis, pk=pk)
        try:
            ligne = refuser_ligne(ligne, request.user)
        except DecisionInvalide as e:
            return Response({"success": False, "message": str(e)}, status=status.HTTP_400_BAD_REQUEST)
        return Response({"success": True, "message": "Ligne refusée.", "devis": DevisSerializer(ligne, context={'request': request}).data})


@extend_schema(
    summary="Envoyer/mettre à jour le devis dans la conversation (gestionnaire)",
    description=(
        "Poste un message récapitulatif du devis dans le fil de discussion, visible par le client "
        "et le gestionnaire (commission jamais incluse). Peut être appelé plusieurs fois tant que "
        "le devis n'a pas été généré — chaque appel renvoie une version à jour du récapitulatif."
    ),
    tags=["Devis"], request=None,
    responses={200: OpenApiResponse(description="Devis envoyé dans la conversation."), 400: OpenApiResponse(description="Aucune ligne de devis pour cette demande.")},
)
class TransmettreDevisView(APIView):
    """POST /api/devis/demandes/<demande_id>/transmettre/ — gestionnaire envoie/renvoie le devis en message"""
    permission_classes = [IsAuthenticated, EstGestionnaireOuAdmin]

    def post(self, request, demande_id):
        demande = get_object_or_404(Demande, pk=demande_id)
        lignes = demande.devis.exclude(statut=Devis.Statut.GENERE)
        if not lignes.exists():
            return Response(
                {"success": False, "message": "Aucune ligne de devis à transmettre pour cette demande (déjà généré ?)."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        lignes.update(statut=Devis.Statut.TRANSMIS, date_mise_a_jour=timezone.now())
        demande.statut = Demande.Statut.DEVIS_ENVOYE
        demande.save(update_fields=['statut', 'date_maj'])

        # Récap SANS commission — c'est un montant interne, jamais visible du client.
       # Récap SANS commission — c'est un montant interne, jamais visible du client.
        recap_lignes = []
        total_client = 0
        for ligne in demande.devis.filter(statut=Devis.Statut.TRANSMIS):
            montant_ligne = ligne.quantite * float(ligne.prix_unitaire) + float(ligne.frais_transport)
            total_client += montant_ligne
            recap_lignes.append(
                f"{ligne.produit} x{ligne.quantite}\n"
                f"  PU : {float(ligne.prix_unitaire):.0f} FCFA · Transport : {float(ligne.frais_transport):.0f} FCFA\n"
                f"  Sous-total : {montant_ligne:.0f} FCFA"
            )

        contenu = "Votre devis est disponible :\n\n" + "\n\n".join(recap_lignes) + f"\n\nTotal : {total_client:.0f} FCFA"
        Message.objects.create(
            conversation=demande.conversation,
            auteur=request.user,
            type=Message.Type.DEVIS,
            contenu=contenu,
            demande=demande,
        )
        Notification.objects.create(
            destinataire=demande.client,
            type=Notification.Type.DEVIS_RECU,
            texte="Vous avez reçu un devis.",
            conversation=demande.conversation,
        )
        return Response({"success": True, "message": "Devis envoyé dans la conversation."})


@extend_schema(
    summary="Générer le PDF du devis et le verrouiller (gestionnaire)",
    description=(
        "À utiliser une fois l'accord du client obtenu en discussion. Génère le PDF, l'upload sur "
        "Cloudinary, et verrouille définitivement les lignes de devis (non modifiables ensuite)."
    ),
    tags=["Devis"], request=None,
    responses={
        200: OpenApiResponse(description="PDF généré avec succès (retourne l'URL du fichier)."),
        400: OpenApiResponse(description="Aucune ligne de devis, ou devis déjà généré."),
    },
)
class GenererPdfDevisView(APIView):
    """POST /api/devis/demandes/<demande_id>/generer-pdf/ — gestionnaire, verrouille le devis + crée la Commande"""
    permission_classes = [IsAuthenticated, EstGestionnaireOuAdmin]

    def post(self, request, demande_id):
        demande = get_object_or_404(Demande, pk=demande_id)
        lignes = demande.devis.all()
        if not lignes.exists():
            return Response({"success": False, "message": "Aucune ligne de devis pour cette demande."}, status=status.HTTP_400_BAD_REQUEST)
        if lignes.filter(statut=Devis.Statut.GENERE).exists():
            return Response({"success": False, "message": "Ce devis a déjà été généré."}, status=status.HTTP_400_BAD_REQUEST)

        try:
            with transaction.atomic():
                buffer = generer_pdf_devis(demande)
                resultat = cloudinary.uploader.upload(
                    buffer, resource_type='raw', folder='sgdst/devis',
                    public_id=f'devis_demande_{demande.id}', overwrite=True, format='pdf',
                    type='upload', access_mode='public',
                )
                url_pdf = resultat.get('secure_url')

                lignes.update(fichier_pdf=url_pdf, statut=Devis.Statut.GENERE, date_mise_a_jour=timezone.now())
                commande = creer_commande_depuis_devis(demande)
        except Exception as e:
            return Response(
                {"success": False, "message": f"Erreur lors de la génération : {e}"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

        return Response({
            "success": True,
            "message": "PDF généré et commande créée.",
            "fichier_pdf": url_pdf,
            "commande_id": commande.id,
            "commande_reference": commande.reference,
        })


class ValiderDevisGlobalView(APIView):
    """POST /api/devis/demandes/<demande_id>/valider/ — client (hérité)"""
    permission_classes = [IsAuthenticated, EstClient]

    def post(self, request, demande_id):
        demande = get_object_or_404(Demande, pk=demande_id)
        decision = request.data.get('decision')
        try:
            demande = valider_devis_globalement(demande, decision, request.user)
        except DecisionInvalide as e:
            return Response({"success": False, "message": str(e)}, status=status.HTTP_400_BAD_REQUEST)
        return Response({"success": True, "message": "Décision enregistrée.", "statut_demande": demande.statut})
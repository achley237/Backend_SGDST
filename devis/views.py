from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView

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
from .services import accepter_ligne, refuser_ligne, valider_devis_globalement, DecisionInvalide
from messagerie.models import Demande, Message, Notification
from messagerie.permissions import EstClient, EstGestionnaireOuAdmin


@extend_schema_view(
    list=extend_schema(
        summary="Lister les lignes de devis",
        description=(
            "Client : retourne uniquement ses propres lignes de devis. "
            "Gestionnaire/Admin : retourne toutes les lignes, filtrables par demande via le paramètre `demande`."
        ),
        tags=["Devis"],
        parameters=[
            OpenApiParameter(
                name='demande',
                type=OpenApiTypes.INT,
                location=OpenApiParameter.QUERY,
                required=False,
                description="ID de la demande dont on veut récupérer les lignes de devis (gestionnaire/admin uniquement).",
            ),
        ],
        responses={200: DevisSerializer(many=True)},
    ),
    retrieve=extend_schema(
        summary="Détail d'une ligne de devis",
        tags=["Devis"],
        responses={200: DevisSerializer},
    ),
    create=extend_schema(
        summary="Créer une ligne de devis (gestionnaire)",
        description="Crée une ligne de devis pour un article d'une demande. Réservé aux gestionnaires/admins.",
        tags=["Devis"],
        request=DevisCreateSerializer,
        responses={201: DevisSerializer},
    ),
    update=extend_schema(
        summary="Modifier une ligne de devis",
        tags=["Devis"],
        responses={200: DevisSerializer},
    ),
    partial_update=extend_schema(
        summary="Modifier partiellement une ligne de devis",
        tags=["Devis"],
        responses={200: DevisSerializer},
    ),
    destroy=extend_schema(
        summary="Supprimer une ligne de devis",
        tags=["Devis"],
        responses={204: OpenApiResponse(description="Ligne de devis supprimée.")},
    ),
)
class DevisViewSet(viewsets.ModelViewSet):
    """
    /api/devis/                     GET (liste) / POST (créer une ligne — gestionnaire)
    /api/devis/<id>/                GET / PATCH / DELETE
    /api/devis/<id>/accepter/       POST (client)
    /api/devis/<id>/refuser/        POST (client)
    """
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        qs = Devis.objects.select_related('demande', 'client', 'gestionnaire', 'article_demande')
        if user.role == 'client':
            return qs.filter(client=user)
        demande_id = self.request.query_params.get('demande')
        if demande_id:
            qs = qs.filter(demande_id=demande_id)
        return qs

    def get_serializer_class(self):
        return DevisCreateSerializer if self.request.method == 'POST' else DevisSerializer

    def get_permissions(self):
        if self.request.method == 'POST':
            return [IsAuthenticated(), EstGestionnaireOuAdmin()]
        return [IsAuthenticated()]

    @extend_schema(
        summary="Accepter une ligne de devis (client)",
        description="Le client accepte une ligne de devis précise. Réservé aux clients.",
        tags=["Devis"],
        request=None,
        responses={
            200: OpenApiResponse(description="Ligne acceptée avec succès."),
            400: OpenApiResponse(description="Décision invalide (ex : statut incompatible)."),
        },
    )
    @action(detail=True, methods=['post'], permission_classes=[IsAuthenticated, EstClient])
    def accepter(self, request, pk=None):
        ligne = get_object_or_404(Devis, pk=pk)
        try:
            ligne = accepter_ligne(ligne, request.user)
        except DecisionInvalide as e:
            return Response({"success": False, "message": str(e)}, status=status.HTTP_400_BAD_REQUEST)
        return Response({"success": True, "message": "Ligne acceptée.", "devis": DevisSerializer(ligne).data})

    @extend_schema(
        summary="Refuser une ligne de devis (client)",
        description="Le client refuse une ligne de devis précise. Réservé aux clients.",
        tags=["Devis"],
        request=None,
        responses={
            200: OpenApiResponse(description="Ligne refusée avec succès."),
            400: OpenApiResponse(description="Décision invalide (ex : statut incompatible)."),
        },
    )
    @action(detail=True, methods=['post'], permission_classes=[IsAuthenticated, EstClient])
    def refuser(self, request, pk=None):
        ligne = get_object_or_404(Devis, pk=pk)
        try:
            ligne = refuser_ligne(ligne, request.user)
        except DecisionInvalide as e:
            return Response({"success": False, "message": str(e)}, status=status.HTTP_400_BAD_REQUEST)
        return Response({"success": True, "message": "Ligne refusée.", "devis": DevisSerializer(ligne).data})


# ---------------------------------------------------------------------------
# Actions au niveau de la Demande (regroupent toutes ses lignes de devis)
# ---------------------------------------------------------------------------
@extend_schema(
    summary="Générer le PDF d'un devis (gestionnaire)",
    description=(
        "Génère le PDF regroupant toutes les lignes de devis d'une demande, "
        "l'upload sur Cloudinary, et met à jour le statut des lignes à « généré »."
    ),
    tags=["Devis"],
    request=None,
    responses={
        200: OpenApiResponse(description="PDF généré et uploadé avec succès (retourne l'URL du fichier)."),
        400: OpenApiResponse(description="Aucune ligne de devis pour cette demande."),
    },
)
class GenererPdfDevisView(APIView):
    """POST /api/devis/demandes/<demande_id>/generer-pdf/ — gestionnaire"""
    permission_classes = [IsAuthenticated, EstGestionnaireOuAdmin]

    def post(self, request, demande_id):
        demande = get_object_or_404(Demande, pk=demande_id)
        lignes = demande.devis.all()
        if not lignes.exists():
            return Response(
                {"success": False, "message": "Aucune ligne de devis pour cette demande."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        buffer = generer_pdf_devis(demande)
        resultat = cloudinary.uploader.upload(
            buffer,
            resource_type='raw',
            folder='sgdst/devis',
            public_id=f'devis_demande_{demande.id}',
            overwrite=True,
            format='pdf',
        )
        url_pdf = resultat.get('secure_url')

        lignes.update(fichier_pdf=url_pdf, statut=Devis.Statut.GENERE, date_mise_a_jour=timezone.now())

        return Response({"success": True, "message": "PDF généré.", "fichier_pdf": url_pdf})


@extend_schema(
    summary="Transmettre le devis au client (gestionnaire)",
    description=(
        "Transmet au client les lignes de devis déjà générées (statut « généré ») d'une demande : "
        "passe leur statut à « transmis », met à jour le statut de la demande, envoie un message "
        "et notifie le client."
    ),
    tags=["Devis"],
    request=None,
    responses={
        200: OpenApiResponse(description="Devis transmis au client avec succès."),
        400: OpenApiResponse(description="Le PDF du devis n'a pas encore été généré."),
    },
)
class TransmettreDevisView(APIView):
    """POST /api/devis/demandes/<demande_id>/transmettre/ — gestionnaire envoie le devis au client"""
    permission_classes = [IsAuthenticated, EstGestionnaireOuAdmin]

    def post(self, request, demande_id):
        demande = get_object_or_404(Demande, pk=demande_id)
        lignes = demande.devis.filter(statut=Devis.Statut.GENERE)
        if not lignes.exists():
            return Response(
                {"success": False, "message": "Générez le PDF avant de transmettre le devis."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        lignes.update(statut=Devis.Statut.TRANSMIS, date_mise_a_jour=timezone.now())
        demande.statut = Demande.Statut.DEVIS_ENVOYE
        demande.save(update_fields=['statut', 'date_maj'])

        Message.objects.create(
            conversation=demande.conversation,
            auteur=request.user,
            type=Message.Type.DEVIS,
            contenu="Votre devis est disponible.",
            demande=demande,
        )
        Notification.objects.create(
            destinataire=demande.client,
            type=Notification.Type.DEVIS_RECU,
            texte="Vous avez reçu un devis.",
            conversation=demande.conversation,
        )
        return Response({"success": True, "message": "Devis transmis au client."})


@extend_schema(
    summary="Valider globalement un devis (client)",
    description=(
        "Le client accepte ou refuse globalement le devis d'une demande. "
        "Corps attendu : `{\"decision\": \"accepter\"|\"refuser\"}`. Réservé aux clients."
    ),
    tags=["Devis"],
    request={
        "application/json": {
            "type": "object",
            "properties": {
                "decision": {
                    "type": "string",
                    "enum": ["accepter", "refuser"],
                    "description": "Décision globale du client sur le devis.",
                },
            },
            "required": ["decision"],
        }
    },
    responses={
        200: OpenApiResponse(description="Décision enregistrée avec succès (retourne le nouveau statut de la demande)."),
        400: OpenApiResponse(description="Décision invalide."),
    },
)
class ValiderDevisGlobalView(APIView):
    """POST /api/devis/demandes/<demande_id>/valider/  body: {"decision": "accepter"|"refuser"} — client"""
    permission_classes = [IsAuthenticated, EstClient]

    def post(self, request, demande_id):
        demande = get_object_or_404(Demande, pk=demande_id)
        decision = request.data.get('decision')
        try:
            demande = valider_devis_globalement(demande, decision, request.user)
        except DecisionInvalide as e:
            return Response({"success": False, "message": str(e)}, status=status.HTTP_400_BAD_REQUEST)
        return Response({"success": True, "message": "Décision enregistrée.", "statut_demande": demande.statut})
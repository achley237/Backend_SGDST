from django.db.models import Q
from django.utils import timezone
from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated

from .models import Transit, MouvementTransit
from .serializers import TransitSerializer, TransitUpdateSerializer, MouvementTransitCreateSerializer
from commandes.models import Commande
from messagerie.permissions import EstGestionnaireOuAdmin

STATUT_DATE_FIELD = {
    Transit.StatutTransit.EN_PREPARATION: 'date_en_preparation',
    Transit.StatutTransit.EN_TRANSIT: 'date_en_transit',
    Transit.StatutTransit.ARRIVE: 'date_arrive',
    Transit.StatutTransit.DISPONIBLE: 'date_disponible',
}


class TransitViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = TransitSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        qs = Transit.objects.select_related('commande', 'commande__client').prefetch_related('mouvements')
        if user.role == 'client':
            qs = qs.filter(commande__client=user)

        q = self.request.query_params.get('q', '').strip()
        if q:
            filtre = (
                Q(reference__icontains=q) |
                Q(numero_suivi__icontains=q) |
                Q(transporteur__icontains=q) |
                Q(commande__reference__icontains=q) |
                Q(commande__client__nom__icontains=q) |
                Q(commande__client__prenom__icontains=q)
            )
            qs = qs.filter(filtre)

        statut = self.request.query_params.get('statut')
        if statut:
            qs = qs.filter(statut_transit=statut)

        return qs.order_by('-date_creation')

    @staticmethod
    def _invalider_cache_mouvements(transit):
        """Évite de renvoyer une liste de mouvements périmée (mise en cache par prefetch_related
        dans get_queryset AVANT l'ajout d'un nouveau mouvement) — sans ça, le nouveau mouvement
        n'apparaît qu'après un rechargement complet de la page."""
        if hasattr(transit, '_prefetched_objects_cache'):
            transit._prefetched_objects_cache.pop('mouvements', None)

    @action(detail=True, methods=['patch'], permission_classes=[IsAuthenticated, EstGestionnaireOuAdmin])
    def informations(self, request, pk=None):
        transit = self.get_object()
        serializer = TransitUpdateSerializer(transit, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response({
            "success": True, "message": "Informations de transit mises à jour.",
            "transit": TransitSerializer(transit).data,
        })

    @action(detail=True, methods=['patch'], permission_classes=[IsAuthenticated, EstGestionnaireOuAdmin])
    def changer_statut(self, request, pk=None):
        transit = self.get_object()
        nouveau_statut = request.data.get('statut_transit')

        if nouveau_statut not in Transit.StatutTransit.values:
            return Response({"success": False, "message": "Statut invalide."}, status=status.HTTP_400_BAD_REQUEST)

        transit.statut_transit = nouveau_statut
        champ_date = STATUT_DATE_FIELD.get(nouveau_statut)
        if champ_date and getattr(transit, champ_date) is None:
            setattr(transit, champ_date, timezone.now())
        transit.save()

        if nouveau_statut == Transit.StatutTransit.DISPONIBLE and transit.commande.statut != Commande.Statut.LIVREE:
            transit.commande.statut = Commande.Statut.LIVREE
            transit.commande.save(update_fields=['statut', 'date_mise_a_jour'])

        return Response({
            "success": True, "message": "Statut du transit mis à jour.",
            "transit": TransitSerializer(transit).data,
        })

    @action(detail=True, methods=['post'], permission_classes=[IsAuthenticated, EstGestionnaireOuAdmin])
    def ajouter_mouvement(self, request, pk=None):
        transit = self.get_object()
        serializer = MouvementTransitCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        MouvementTransit.objects.create(transit=transit, **serializer.validated_data)

        self._invalider_cache_mouvements(transit)

        return Response({
            "success": True, "message": "Mouvement ajouté.",
            "transit": TransitSerializer(transit).data,
        })
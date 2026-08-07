from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from devis.models import Devis
from messagerie.models import Message
from users.models import Utilisateur


class DocumentsView(APIView):
    """
    GET /api/documents/?q=...
    Agrège deux sources en lecture seule : factures (Devis.fichier_pdf) et
    bordereaux (Message.est_bordereau=True). Filtré sur le client connecté si applicable.
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user
        q = request.query_params.get('q', '').strip().lower()

        # ── Factures : une entrée par demande (dernière ligne générée) ──
        devis_qs = Devis.objects.filter(statut=Devis.Statut.GENERE).exclude(fichier_pdf='').select_related('client', 'demande')
        if user.role == Utilisateur.Role.CLIENT:
            devis_qs = devis_qs.filter(client=user)

        vues_demandes = set()
        factures = []
        for d in devis_qs.order_by('-date_mise_a_jour'):
            if d.demande_id in vues_demandes:
                continue
            vues_demandes.add(d.demande_id)
            factures.append({
                'type': 'facture',
                'id': f'facture-{d.demande_id}',
                'titre': f"Facture — Demande #{d.demande_id}",
                'url': d.fichier_pdf,
                'date': d.date_mise_a_jour,
                'demande_id': d.demande_id,
                'commande_id': None,
                'commande_reference': None,
                'client_nom': d.client.nom_complet,
            })

        # ── Bordereaux ──
        bordereaux_qs = Message.objects.filter(est_bordereau=True).select_related('commande', 'commande__client', 'commande__demande')
        if user.role == Utilisateur.Role.CLIENT:
            bordereaux_qs = bordereaux_qs.filter(conversation__client=user)

        bordereaux = []
        for m in bordereaux_qs.order_by('-date_envoi'):
            bordereaux.append({
                'type': 'bordereau',
                'id': f'bordereau-{m.id}',
                'titre': f"Bordereau — {m.commande.reference}" if m.commande else "Bordereau",
                'url': m.fichier_url,
                'date': m.date_envoi,
                'demande_id': m.commande.demande_id if m.commande else None,
                'commande_id': m.commande_id,
                'commande_reference': m.commande.reference if m.commande else None,
                'client_nom': m.commande.client.nom_complet if m.commande else None,
            })

        documents = factures + bordereaux

        if q:
            documents = [
                doc for doc in documents
                if q in (doc.get('titre') or '').lower()
                or q in (doc.get('client_nom') or '').lower()
                or q in str(doc.get('demande_id') or '')
                or q in (doc.get('commande_reference') or '').lower()
            ]

        documents.sort(key=lambda d: d['date'], reverse=True)

        return Response({"success": True, "resultats": documents})
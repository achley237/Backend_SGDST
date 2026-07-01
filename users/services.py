"""
users/services.py
Logique métier séparée des views :
  - Génération des tokens JWT avec claims personnalisés
  - Helpers de récupération du profil selon le rôle
"""

from rest_framework_simplejwt.tokens import RefreshToken
from .models import Utilisateur, Client, Gestionnaire, Administrateur


def generer_tokens(user: Utilisateur) -> dict:
    """
    Génère access + refresh token JWT avec des claims métier supplémentaires :
      - email, role, nom, prenom
    Ces claims sont lisibles côté Angular/Ionic sans appel API supplémentaire.
    """
    refresh = RefreshToken.for_user(user)

    # Claims personnalisés injectés dans le payload JWT
    refresh['email']  = user.email
    refresh['role']   = user.role
    refresh['nom']    = user.nom
    refresh['prenom'] = user.prenom

    return {
        'refresh': str(refresh),
        'access':  str(refresh.access_token),
    }


def get_profil_serialise(user: Utilisateur) -> dict:
    """
    Retourne les données du profil selon le rôle de l'utilisateur.
    Utilisé dans la réponse login pour envoyer les infos complètes.
    """
    from .serializers import (
        ClientReadSerializer,
        GestionnaireReadSerializer,
        AdministrateurReadSerializer,
        UtilisateurReadSerializer,
    )

    if user.role == Utilisateur.Role.CLIENT:
        try:
            profil = Client.objects.get(pk=user.pk)
            return ClientReadSerializer(profil).data
        except Client.DoesNotExist:
            pass

    elif user.role == Utilisateur.Role.GESTIONNAIRE:
        try:
            profil = Gestionnaire.objects.get(pk=user.pk)
            return GestionnaireReadSerializer(profil).data
        except Gestionnaire.DoesNotExist:
            pass

    elif user.role == Utilisateur.Role.ADMIN:
        try:
            profil = Administrateur.objects.get(pk=user.pk)
            return AdministrateurReadSerializer(profil).data
        except Administrateur.DoesNotExist:
            pass

    # Fallback générique
    return UtilisateurReadSerializer(user).data


def url_redirection_par_role(role: str) -> str:
    """
    Retourne la route frontend cible selon le rôle.
    Correspond au diagramme de séquence 'Redirection selon rôle'.
    """
    routes = {
        Utilisateur.Role.ADMIN:        '/admin/dashboard',
        Utilisateur.Role.GESTIONNAIRE: '/gestionnaire/dashboard',
        Utilisateur.Role.CLIENT:       '/client/mon-dossier',
    }
    return routes.get(role, '/login')
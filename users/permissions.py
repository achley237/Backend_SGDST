"""
users/permissions.py
Permissions personnalisées basées sur le rôle métier (role field).
"""

from rest_framework.permissions import BasePermission
from .models import Utilisateur


class IsAdmin(BasePermission):
    """
    Autorise uniquement les utilisateurs avec le rôle 'admin'.
    Utilisé pour protéger les endpoints de création de comptes
    Gestionnaire et Administrateur.
    """
    message = "Accès réservé aux administrateurs."

    def has_permission(self, request, view):
        return (
            request.user.is_authenticated and
            request.user.role == Utilisateur.Role.ADMIN
        )


class IsGestionnaire(BasePermission):
    """
    Autorise uniquement les utilisateurs avec le rôle 'gestionnaire'.
    """
    message = "Accès réservé aux gestionnaires."

    def has_permission(self, request, view):
        return (
            request.user.is_authenticated and
            request.user.role == Utilisateur.Role.GESTIONNAIRE
        )


class IsClient(BasePermission):
    """
    Autorise uniquement les utilisateurs avec le rôle 'client'.
    """
    message = "Accès réservé aux clients."

    def has_permission(self, request, view):
        return (
            request.user.is_authenticated and
            request.user.role == Utilisateur.Role.CLIENT
        )


class IsClientOwner(BasePermission):
    """
    Autorise uniquement le client à modifier SON PROPRE profil.
    Combine la vérification du rôle ET de la propriété de l'objet.
    Gestionnaire et Administrateur sont exclus, même sur leur propre fiche.
    """
    message = "Seul le client peut modifier son propre profil."

    def has_permission(self, request, view):
        return (
            request.user.is_authenticated and
            request.user.role == Utilisateur.Role.CLIENT
        )

    def has_object_permission(self, request, view, obj):
        return obj.pk == request.user.pk


class IsAdminOrGestionnaire(BasePermission):
    """
    Autorise Admin et Gestionnaire (opérations backoffice partagées).
    """
    message = "Accès réservé aux administrateurs et gestionnaires."

    def has_permission(self, request, view):
        return (
            request.user.is_authenticated and
            request.user.role in (
                Utilisateur.Role.ADMIN,
                Utilisateur.Role.GESTIONNAIRE,
            )
        )
from rest_framework.permissions import BasePermission
from users.models import Utilisateur


class EstClient(BasePermission):
    message = "Réservé aux clients."

    def has_permission(self, request, view):
        return request.user.is_authenticated and request.user.role == Utilisateur.Role.CLIENT


class EstGestionnaireOuAdmin(BasePermission):
    message = "Réservé aux gestionnaires et administrateurs."

    def has_permission(self, request, view):
        return request.user.is_authenticated and request.user.role in (
            Utilisateur.Role.GESTIONNAIRE, Utilisateur.Role.ADMIN
        )
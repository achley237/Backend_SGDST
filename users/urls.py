"""
users/urls.py
Routes de l'app users.

À inclure dans sgdst/urls.py :
    path('api/users/', include('users.urls')),
"""

from django.urls import path
from rest_framework_simplejwt.views import TokenRefreshView

from .views import (
    RegisterClientView,
    RegisterGestionnaireView,
    RegisterAdministrateurView,
    LoginView,
    LogoutView,
    MeView,
    UpdateProfilClientView,
    ChangePasswordClientView,
    PhotoProfilView,
    ListeUtilisateursAdminView,
    ListeClientsView,
    ListeGestionnairesAdminView,
    ToggleActivationView,
)

urlpatterns = [
    # ── Inscription ────────────────────────────────────────────────
    path('register/client/',         RegisterClientView.as_view(),         name='register-client'),
    path('register/gestionnaire/',   RegisterGestionnaireView.as_view(),   name='register-gestionnaire'),
    path('register/administrateur/', RegisterAdministrateurView.as_view(), name='register-administrateur'),

    # ── Authentification ───────────────────────────────────────────
    path('login/',         LoginView.as_view(),        name='login'),
    path('logout/',        LogoutView.as_view(),        name='logout'),
    path('token/refresh/', TokenRefreshView.as_view(), name='token-refresh'),

    # ── Profil connecté ────────────────────────────────────────────
    path('me/',              MeView.as_view(),               name='me'),
    path('me/profil/',       UpdateProfilClientView.as_view(),   name='update-profil-client'),
    path('me/mot-de-passe/', ChangePasswordClientView.as_view(), name='change-password-client'),
     path('me/photo/',        PhotoProfilView.as_view(),          name='photo-profil'),

    # ── Gestion des utilisateurs (Admin) ───────────────────────────
    path('admin/utilisateurs/',                      ListeUtilisateursAdminView.as_view(),    name='admin-liste-utilisateurs'),
    path('admin/utilisateurs/gestionnaires/',         ListeGestionnairesAdminView.as_view(),   name='admin-liste-gestionnaires'),
    path('admin/utilisateurs/<int:pk>/toggle-activation/', ToggleActivationView.as_view(),    name='admin-toggle-activation'),

    # ── Gestion des clients (Gestionnaire + Admin) ─────────────────
    path('gestionnaire/clients/', ListeClientsView.as_view(), name='gestionnaire-liste-clients'),
]


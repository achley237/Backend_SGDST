from django.contrib import admin
from django.urls import path, include
from rest_framework_simplejwt.views import TokenRefreshView
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

from users.views import (
    RegisterClientView,
    RegisterGestionnaireView,
    RegisterAdministrateurView,
    LoginView,
    LogoutView,
    MeView,
)
from messagerie.views import MonDossierView

urlpatterns = [
    path('django-admin/', admin.site.urls),

    # ── Apps ────────────────────────────────────────────────────────
    path('api/users/',      include('users.urls')),
    path('api/messagerie/', include('messagerie.urls')),
    path('api/devis/',      include('devis.urls')),
    path('api/commandes/',  include('commandes.urls')),
    path('api/transit/', include('transit.urls')),
    path('api/documents/', include('documents.urls')),
    path('api/rapports/', include('rapports.urls')),

    # ── Alias explicite attendu par le frontend ────────────────────
    path('api/client/mon-dossier/', MonDossierView.as_view(), name='client-mon-dossier'),

    # ── Swagger / OpenAPI ───────────────────────────────────────────
    path('api/schema/',  SpectacularAPIView.as_view(),  name='schema'),
    path('api/docs/',    SpectacularSwaggerView.as_view(url_name='schema'), name='swagger-ui'),

]
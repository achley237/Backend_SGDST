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

urlpatterns = [
    path('django-admin/', admin.site.urls),

    # ── Apps ────────────────────────────────────────────────────────
    path('api/users/', include('users.urls')),
    # path('api/devis/',     include('devis.urls')),
    # path('api/commandes/', include('commandes.urls')),
    # path('api/transit/',   include('transit.urls')),
    # path('api/documents/', include('documents.urls')),

    # ── Swagger / OpenAPI ───────────────────────────────────────────
    path('api/schema/',  SpectacularAPIView.as_view(),  name='schema'),
    path('api/docs/',    SpectacularSwaggerView.as_view(url_name='schema'), name='swagger-ui'),
]
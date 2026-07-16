from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import views

app_name = 'devis'

router = DefaultRouter()
router.register(r'', views.DevisViewSet, basename='devis')

urlpatterns = [
    # Actions groupées au niveau d'une demande (avant le router pour éviter les conflits de route)
    path('demandes/<int:demande_id>/generer-pdf/', views.GenererPdfDevisView.as_view(), name='generer-pdf'),
    path('demandes/<int:demande_id>/transmettre/', views.TransmettreDevisView.as_view(), name='transmettre'),
    path('demandes/<int:demande_id>/valider/', views.ValiderDevisGlobalView.as_view(), name='valider-global'),

    path('', include(router.urls)),
]
from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import views

app_name = 'commandes'

router = DefaultRouter()
router.register(r'', views.CommandeViewSet, basename='commande')

urlpatterns = [
    path('', include(router.urls)),
]
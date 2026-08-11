from django.urls import path
from .views import RapportStatsView, RapportExportPdfView

urlpatterns = [
    path('stats/', RapportStatsView.as_view(), name='rapport-stats'),
    path('export-pdf/', RapportExportPdfView.as_view(), name='rapport-export-pdf'),
]
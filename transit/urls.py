from rest_framework.routers import DefaultRouter
from . import views

router = DefaultRouter()
router.register(r'', views.TransitViewSet, basename='transit')

urlpatterns = router.urls
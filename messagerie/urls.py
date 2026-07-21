from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import views

app_name = 'messagerie'

router = DefaultRouter()
router.register(r'conversations', views.ConversationViewSet, basename='conversation')
router.register(r'messages', views.MessageViewSet, basename='message')
router.register(r'demandes', views.DemandeViewSet, basename='demande')
router.register(r'notifications', views.NotificationViewSet, basename='notification')

urlpatterns = [
    path('messages/upload/', views.MessageUploadView.as_view(), name='message-upload'),
    path('', include(router.urls)),
]
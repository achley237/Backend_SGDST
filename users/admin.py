# users/admin.py
from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from .models import Utilisateur, Client, Gestionnaire, Administrateur


@admin.register(Utilisateur)
class UtilisateurAdmin(BaseUserAdmin):
    list_display  = ('email', 'nom', 'prenom', 'role', 'est_active', 'date_creation')
    list_filter   = ('role', 'est_active')
    search_fields = ('email', 'nom', 'prenom')
    ordering      = ('-date_creation',)
    fieldsets = (
        (None,          {'fields': ('email', 'password')}),
        ('Informations', {'fields': ('nom', 'prenom', 'role', 'est_active')}),
        ('Permissions', {'fields': ('is_staff', 'is_superuser', 'groups', 'user_permissions')}),
    )
    add_fieldsets = (
        (None, {
            'classes': ('wide',),
            'fields':  ('email', 'nom', 'prenom', 'role', 'password1', 'password2'),
        }),
    )


@admin.register(Client)
class ClientAdmin(admin.ModelAdmin):
    list_display  = ('email', 'nom_complet', 'telephone', 'pays', 'est_active')
    search_fields = ('email', 'nom', 'prenom', 'telephone')
    list_filter   = ('pays', 'est_active')


@admin.register(Gestionnaire)
class GestionnaireAdmin(admin.ModelAdmin):
    list_display  = ('email', 'nom_complet', 'telephone', 'est_active')
    search_fields = ('email', 'nom', 'prenom')


@admin.register(Administrateur)
class AdministrateurAdmin(admin.ModelAdmin):
    list_display  = ('email', 'nom_complet', 'creer_compte', 'configurer')
    search_fields = ('email', 'nom', 'prenom')
"""
users/serializers.py
Serializers pour l'inscription et la connexion des trois types d'utilisateurs :
  - Client        (register uniquement — accès public)
  - Gestionnaire  (register réservé Admin)
  - Administrateur(register réservé Admin)
  - Login         (commun à tous les rôles)
"""

from rest_framework import serializers
from django.contrib.auth import authenticate
from .models import Utilisateur, Client, Gestionnaire, Administrateur


# ─────────────────────────────────────────────
#  REGISTER — Client  (inscription publique)
# ─────────────────────────────────────────────
class RegisterClientSerializer(serializers.ModelSerializer):
    password  = serializers.CharField(write_only=True, min_length=8, style={'input_type': 'password'})
    password2 = serializers.CharField(write_only=True, label="Confirmer le mot de passe", style={'input_type': 'password'})

    class Meta:
        model  = Client
        fields = [
            'nom', 'prenom', 'email',
            'telephone', 'adresse', 'pays',
            'password', 'password2',
        ]

    def validate_email(self, value):
        if Utilisateur.objects.filter(email=value).exists():
            raise serializers.ValidationError("Un compte avec cet email existe déjà.")
        return value

    def validate(self, attrs):
        if attrs['password'] != attrs['password2']:
            raise serializers.ValidationError({"password2": "Les mots de passe ne correspondent pas."})
        return attrs

    def create(self, validated_data):
        validated_data.pop('password2')
        password = validated_data.pop('password')

        client = Client(**validated_data)
        client.role = Utilisateur.Role.CLIENT
        client.set_password(password)
        client.save()
        return client


# ─────────────────────────────────────────────
#  UPDATE PROFIL — Client uniquement
# ─────────────────────────────────────────────
class UpdateProfilClientSerializer(serializers.ModelSerializer):
    """
    Permet au client de modifier ses propres informations.
    L'email n'est PAS modifiable ici (identifiant de connexion sensible) ;
    le mot de passe a un endpoint dédié (voir ChangePasswordSerializer).
    """

    class Meta:
        model  = Client
        fields = ['nom', 'prenom', 'telephone', 'adresse', 'pays']
        extra_kwargs = {
            'nom':       {'required': False},
            'prenom':    {'required': False},
            'telephone': {'required': False},
            'adresse':   {'required': False},
            'pays':      {'required': False},
        }

    def update(self, instance, validated_data):
        for field, value in validated_data.items():
            setattr(instance, field, value)
        instance.save()
        return instance


class ChangePasswordSerializer(serializers.Serializer):
    """
    Changement de mot de passe — réservé au client connecté (modification de son propre compte).
    """
    ancien_password   = serializers.CharField(write_only=True, style={'input_type': 'password'})
    nouveau_password  = serializers.CharField(write_only=True, min_length=8, style={'input_type': 'password'})
    nouveau_password2 = serializers.CharField(write_only=True, style={'input_type': 'password'})

    def validate_ancien_password(self, value):
        user = self.context['request'].user
        if not user.check_password(value):
            raise serializers.ValidationError("Ancien mot de passe incorrect.")
        return value

    def validate(self, attrs):
        if attrs['nouveau_password'] != attrs['nouveau_password2']:
            raise serializers.ValidationError({"nouveau_password2": "Les mots de passe ne correspondent pas."})
        return attrs

    def save(self, **kwargs):
        user = self.context['request'].user
        user.set_password(self.validated_data['nouveau_password'])
        user.save(update_fields=['password'])
        return user

# ─────────────────────────────────────────────
#  PHOTO DE PROFIL — tout utilisateur connecté
# ─────────────────────────────────────────────
class PhotoProfilSerializer(serializers.ModelSerializer):
    photo = serializers.ImageField(required=True)

    class Meta:
        model  = Utilisateur
        fields = ['photo']

    def validate_photo(self, value):
        max_size_mb = 5
        if value.size > max_size_mb * 1024 * 1024:
            raise serializers.ValidationError(f"L'image ne doit pas dépasser {max_size_mb} Mo.")
        if not value.content_type.startswith('image/'):
            raise serializers.ValidationError("Le fichier doit être une image.")
        return value

# ─────────────────────────────────────────────
#  REGISTER — Gestionnaire  (réservé Admin)
# ─────────────────────────────────────────────
class RegisterGestionnaireSerializer(serializers.ModelSerializer):
    password  = serializers.CharField(write_only=True, min_length=8, style={'input_type': 'password'})
    password2 = serializers.CharField(write_only=True, label="Confirmer le mot de passe", style={'input_type': 'password'})

    class Meta:
        model  = Gestionnaire
        fields = [
            'nom', 'prenom', 'email',
            'telephone',
            'password', 'password2',
        ]

    def validate_email(self, value):
        if Utilisateur.objects.filter(email=value).exists():
            raise serializers.ValidationError("Un compte avec cet email existe déjà.")
        return value

    def validate(self, attrs):
        if attrs['password'] != attrs['password2']:
            raise serializers.ValidationError({"password2": "Les mots de passe ne correspondent pas."})
        return attrs

    def create(self, validated_data):
        validated_data.pop('password2')
        password = validated_data.pop('password')

        gestionnaire = Gestionnaire(**validated_data)
        gestionnaire.role = Utilisateur.Role.GESTIONNAIRE
        gestionnaire.set_password(password)
        gestionnaire.save()
        return gestionnaire


# ─────────────────────────────────────────────
#  REGISTER — Administrateur  (réservé Admin)
# ─────────────────────────────────────────────
class RegisterAdministrateurSerializer(serializers.ModelSerializer):
    password  = serializers.CharField(write_only=True, min_length=8, style={'input_type': 'password'})
    password2 = serializers.CharField(write_only=True, label="Confirmer le mot de passe", style={'input_type': 'password'})

    class Meta:
        model  = Administrateur
        fields = [
            'nom', 'prenom', 'email',
            'creer_compte', 'configurer',
            'password', 'password2',
        ]

    def validate_email(self, value):
        if Utilisateur.objects.filter(email=value).exists():
            raise serializers.ValidationError("Un compte avec cet email existe déjà.")
        return value

    def validate(self, attrs):
        if attrs['password'] != attrs['password2']:
            raise serializers.ValidationError({"password2": "Les mots de passe ne correspondent pas."})
        return attrs

    def create(self, validated_data):
        validated_data.pop('password2')
        password = validated_data.pop('password')

        admin = Administrateur(**validated_data)
        admin.role         = Utilisateur.Role.ADMIN
        admin.is_staff     = True
        admin.is_superuser = True
        admin.set_password(password)
        admin.save()
        return admin


# ─────────────────────────────────────────────
#  LOGIN — Commun à tous les rôles
# ─────────────────────────────────────────────
class LoginSerializer(serializers.Serializer):
    email    = serializers.EmailField()
    password = serializers.CharField(write_only=True, style={'input_type': 'password'})

    def validate(self, attrs):
        email    = attrs.get('email')
        password = attrs.get('password')

        # Authentification via le backend Django (vérifie password_hash)
        user = authenticate(request=self.context.get('request'), email=email, password=password)

        if not user:
            raise serializers.ValidationError(
                {"detail": "Email ou mot de passe incorrect."},
                code='authentication'
            )

        if not user.est_active:
            raise serializers.ValidationError(
                {"detail": "Ce compte a été désactivé. Contactez l'administrateur."},
                code='inactive'
            )

        attrs['user'] = user
        return attrs


# ─────────────────────────────────────────────
#  Serializers de réponse (lecture seule)
#  ⚠️ CORRECTION : ajout du champ 'role' partout — il manquait
#  sur ClientReadSerializer, GestionnaireReadSerializer et
#  AdministrateurReadSerializer, ce qui empêchait le frontend
#  de récupérer le rôle de l'utilisateur connecté.
# ─────────────────────────────────────────────
class ClientReadSerializer(serializers.ModelSerializer):
    photo_url = serializers.ReadOnlyField()

    class Meta:
        model  = Client
        fields = ['id', 'nom', 'prenom', 'email', 'role', 'photo_url', 'telephone', 'adresse', 'pays', 'date_creation']

class GestionnaireReadSerializer(serializers.ModelSerializer):
    photo_url = serializers.ReadOnlyField()

    class Meta:
        model  = Gestionnaire
        fields = ['id', 'nom', 'prenom', 'email', 'role', 'photo_url', 'telephone', 'date_creation']

class AdministrateurReadSerializer(serializers.ModelSerializer):
    photo_url = serializers.ReadOnlyField()

    class Meta:
        model  = Administrateur
        fields = ['id', 'nom', 'prenom', 'email', 'role', 'photo_url', 'creer_compte', 'configurer', 'date_creation']


# Serializer générique pour la réponse login (indépendant du rôle)
class UtilisateurReadSerializer(serializers.ModelSerializer):
    photo_url = serializers.ReadOnlyField()

    class Meta:
        model  = Utilisateur
        fields = ['id', 'nom', 'prenom', 'email', 'role', 'photo_url', 'date_creation']

# ─────────────────────────────────────────────
#  LISTE — Admin : tous les utilisateurs
# ─────────────────────────────────────────────
class UtilisateurListSerializer(serializers.ModelSerializer):
    nom_complet = serializers.SerializerMethodField()

    class Meta:
        model  = Utilisateur
        fields = [
            'id', 'nom', 'prenom', 'nom_complet',
            'email', 'role', 'est_active', 'date_creation',
        ]

    def get_nom_complet(self, obj) -> str:
        return f"{obj.prenom} {obj.nom}"


class ClientListSerializer(serializers.ModelSerializer):
    nom_complet = serializers.SerializerMethodField()

    class Meta:
        model  = Client
        fields = [
            'id', 'nom', 'prenom', 'nom_complet',
            'email', 'telephone', 'pays', 'adresse',
            'est_active', 'date_creation',
        ]

    def get_nom_complet(self, obj) -> str:
        return f"{obj.prenom} {obj.nom}"


class GestionnaireListSerializer(serializers.ModelSerializer):
    nom_complet = serializers.SerializerMethodField()

    class Meta:
        model  = Gestionnaire
        fields = [
            'id', 'nom', 'prenom', 'nom_complet',
            'email', 'telephone',
            'est_active', 'date_creation',
        ]

    def get_nom_complet(self, obj) -> str:
        return f"{obj.prenom} {obj.nom}"


# ─────────────────────────────────────────────
#  TOGGLE ACTIVATION — Admin uniquement
# ─────────────────────────────────────────────
class ToggleActivationSerializer(serializers.Serializer):
    est_active = serializers.BooleanField(
        required=False,
        help_text="true = activer, false = désactiver. Omis = bascule automatique."
    )
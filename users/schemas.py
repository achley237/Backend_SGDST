"""
users/schemas.py
Schémas OpenAPI inline utilisés par drf-spectacular pour générer
la documentation Swagger de l'app users.
"""

from drf_spectacular.utils import OpenApiExample, OpenApiResponse, inline_serializer
from rest_framework import serializers


# ─────────────────────────────────────────────────────────────────────────────
#  Schémas de réponse réutilisables
# ─────────────────────────────────────────────────────────────────────────────

# Objet tokens JWT
TokensSchema = inline_serializer(
    name='Tokens',
    fields={
        'access':  serializers.CharField(help_text="JWT access token (durée : 2h)"),
        'refresh': serializers.CharField(help_text="JWT refresh token (durée : 7j)"),
    }
)

# Profil générique retourné dans login / me
ProfilUtilisateurSchema = inline_serializer(
    name='ProfilUtilisateur',
    fields={
        'id':           serializers.IntegerField(),
        'nom':          serializers.CharField(),
        'prenom':       serializers.CharField(),
        'email':        serializers.EmailField(),
        'role':         serializers.ChoiceField(choices=['admin', 'gestionnaire', 'client']),
        'date_creation': serializers.DateTimeField(),
    }
)

# Réponse login réussie
LoginSuccessSchema = inline_serializer(
    name='LoginSuccess',
    fields={
        'success':  serializers.BooleanField(default=True),
        'message':  serializers.CharField(default="Connexion réussie."),
        'tokens':   TokensSchema,
        'user':     ProfilUtilisateurSchema,
        'redirect': serializers.CharField(
            help_text="Route frontend selon le rôle : /admin/dashboard | /gestionnaire/dashboard | /client/mon-dossier"
        ),
    }
)

# Réponse register client réussie
RegisterClientSuccessSchema = inline_serializer(
    name='RegisterClientSuccess',
    fields={
        'success':  serializers.BooleanField(default=True),
        'message':  serializers.CharField(default="Compte client créé avec succès."),
        'tokens':   TokensSchema,
        'user':     inline_serializer(
            name='ProfilClientCreation',
            fields={
                'id':           serializers.IntegerField(),
                'nom':          serializers.CharField(),
                'prenom':       serializers.CharField(),
                'email':        serializers.EmailField(),
                'telephone':    serializers.CharField(),
                'adresse':      serializers.CharField(),
                'pays':         serializers.CharField(),
                'date_creation': serializers.DateTimeField(),
            }
        ),
        'redirect': serializers.CharField(default="/client/mon-dossier"),
    }
)

# Réponse register gestionnaire/admin réussie (sans tokens)
RegisterStaffSuccessSchema = inline_serializer(
    name='RegisterStaffSuccess',
    fields={
        'success': serializers.BooleanField(default=True),
        'message': serializers.CharField(),
        'user':    ProfilUtilisateurSchema,
    }
)

# Réponse profil /me
MeSuccessSchema = inline_serializer(
    name='MeSuccess',
    fields={
        'success': serializers.BooleanField(default=True),
        'user':    ProfilUtilisateurSchema,
    }
)

# Réponse logout
LogoutSuccessSchema = inline_serializer(
    name='LogoutSuccess',
    fields={
        'success': serializers.BooleanField(default=True),
        'message': serializers.CharField(default="Déconnexion réussie."),
    }
)

# Réponse d'erreur générique
ErrorSchema = inline_serializer(
    name='ErrorResponse',
    fields={
        'success': serializers.BooleanField(default=False),
        'errors':  serializers.DictField(
            child=serializers.ListField(child=serializers.CharField()),
            help_text="Dictionnaire champ → liste d'erreurs"
        ),
    }
)

# Réponse erreur simple (message)
ErrorMessageSchema = inline_serializer(
    name='ErrorMessage',
    fields={
        'success': serializers.BooleanField(default=False),
        'message': serializers.CharField(),
    }
)


# ─────────────────────────────────────────────────────────────────────────────
#  Exemples de requêtes / réponses pour chaque endpoint
# ─────────────────────────────────────────────────────────────────────────────

# ── Register Client ──────────────────────────────────────────────────────────
REGISTER_CLIENT_REQUEST_EXAMPLE = OpenApiExample(
    name='Exemple inscription client',
    value={
        "nom": "Foulefack",
        "prenom": "Danielle",
        "email": "danielle@client.cm",
        "telephone": "+237690123456",
        "adresse": "Rue Ahmadou Ahidjo, Yaoundé",
        "pays": "Cameroun",
        "password": "MonPass2025!",
        "password2": "MonPass2025!"
    },
    request_only=True,
)

REGISTER_CLIENT_SUCCESS_EXAMPLE = OpenApiExample(
    name='Inscription réussie',
    value={
        "success": True,
        "message": "Compte client créé avec succès.",
        "tokens": {
            "access": "eyJhbGci...access",
            "refresh": "eyJhbGci...refresh"
        },
        "user": {
            "id": 5,
            "nom": "Foulefack",
            "prenom": "Danielle",
            "email": "danielle@client.cm",
            "telephone": "+237690123456",
            "adresse": "Rue Ahmadou Ahidjo, Yaoundé",
            "pays": "Cameroun",
            "date_creation": "2025-09-01T08:30:00Z"
        },
        "redirect": "/client/mon-dossier"
    },
    response_only=True,
    status_codes=['201'],
)

REGISTER_CLIENT_ERROR_EXAMPLE = OpenApiExample(
    name='Email déjà utilisé',
    value={
        "success": False,
        "errors": {
            "email": ["Un compte avec cet email existe déjà."]
        }
    },
    response_only=True,
    status_codes=['400'],
)

# ── Register Gestionnaire ────────────────────────────────────────────────────
REGISTER_GESTIONNAIRE_REQUEST_EXAMPLE = OpenApiExample(
    name='Exemple inscription gestionnaire',
    value={
        "nom": "Mballa",
        "prenom": "Eric",
        "email": "eric.mballa@skybridge.cm",
        "telephone": "+237699000001",
        "password": "GestPass2025!",
        "password2": "GestPass2025!"
    },
    request_only=True,
)

REGISTER_GESTIONNAIRE_SUCCESS_EXAMPLE = OpenApiExample(
    name='Gestionnaire créé',
    value={
        "success": True,
        "message": "Compte gestionnaire créé pour Eric Mballa.",
        "user": {
            "id": 3,
            "nom": "Mballa",
            "prenom": "Eric",
            "email": "eric.mballa@skybridge.cm",
            "role": "gestionnaire",
            "date_creation": "2025-09-01T10:00:00Z"
        }
    },
    response_only=True,
    status_codes=['201'],
)

# ── Register Administrateur ──────────────────────────────────────────────────
REGISTER_ADMIN_REQUEST_EXAMPLE = OpenApiExample(
    name='Exemple inscription administrateur',
    value={
        "nom": "Tafon",
        "prenom": "Sylvana",
        "email": "sylvana@altik.cm",
        "creer_compte": True,
        "configurer": True,
        "password": "AdminPass2025!",
        "password2": "AdminPass2025!"
    },
    request_only=True,
)

REGISTER_ADMIN_SUCCESS_EXAMPLE = OpenApiExample(
    name='Administrateur créé',
    value={
        "success": True,
        "message": "Compte administrateur créé pour Sylvana Tafon.",
        "user": {
            "id": 1,
            "nom": "Tafon",
            "prenom": "Sylvana",
            "email": "sylvana@altik.cm",
            "role": "admin",
            "date_creation": "2025-09-01T07:00:00Z"
        }
    },
    response_only=True,
    status_codes=['201'],
)

# ── Login ────────────────────────────────────────────────────────────────────
LOGIN_REQUEST_EXAMPLE = OpenApiExample(
    name='Connexion gestionnaire',
    value={
        "email": "eric.mballa@skybridge.cm",
        "password": "GestPass2025!"
    },
    request_only=True,
)

LOGIN_SUCCESS_EXAMPLE = OpenApiExample(
    name='Connexion réussie (gestionnaire)',
    value={
        "success": True,
        "message": "Connexion réussie.",
        "tokens": {
            "access":  "eyJhbGci...access",
            "refresh": "eyJhbGci...refresh"
        },
        "user": {
            "id": 3,
            "nom": "Mballa",
            "prenom": "Eric",
            "email": "eric.mballa@skybridge.cm",
            "role": "gestionnaire",
            "date_creation": "2025-09-01T10:00:00Z"
        },
        "redirect": "/gestionnaire/dashboard"
    },
    response_only=True,
    status_codes=['200'],
)

LOGIN_ERROR_EXAMPLE = OpenApiExample(
    name='Identifiants incorrects',
    value={
        "success": False,
        "errors": {
            "detail": ["Email ou mot de passe incorrect."]
        }
    },
    response_only=True,
    status_codes=['401'],
)

# ── Logout ───────────────────────────────────────────────────────────────────
LOGOUT_REQUEST_EXAMPLE = OpenApiExample(
    name='Déconnexion',
    value={"refresh": "eyJhbGci...refresh"},
    request_only=True,
)

LOGOUT_SUCCESS_EXAMPLE = OpenApiExample(
    name='Déconnexion réussie',
    value={"success": True, "message": "Déconnexion réussie."},
    response_only=True,
    status_codes=['200'],
)

# ── Me ───────────────────────────────────────────────────────────────────────
ME_SUCCESS_EXAMPLE = OpenApiExample(
    name='Profil admin connecté',
    value={
        "success": True,
        "user": {
            "id": 1,
            "nom": "Tafon",
            "prenom": "Sylvana",
            "email": "sylvana@altik.cm",
            "role": "admin",
            "date_creation": "2025-09-01T07:00:00Z"
        }
    },
    response_only=True,
    status_codes=['200'],
)

UNAUTHORIZED_EXAMPLE = OpenApiExample(
    name='Non authentifié',
    value={"detail": "Authentication credentials were not provided."},
    response_only=True,
    status_codes=['401'],
)

FORBIDDEN_EXAMPLE = OpenApiExample(
    name='Accès refusé',
    value={"detail": "Accès réservé aux administrateurs."},
    response_only=True,
    status_codes=['403'],
)


# ─────────────────────────────────────────────────────────────────────────────
#  Modification de profil — Client uniquement
# ─────────────────────────────────────────────────────────────────────────────

UpdateProfilSuccessSchema = inline_serializer(
    name='UpdateProfilSuccess',
    fields={
        'success': serializers.BooleanField(default=True),
        'message': serializers.CharField(default="Profil mis à jour avec succès."),
        'user': inline_serializer(
            name='ProfilClientMisAJour',
            fields={
                'id':           serializers.IntegerField(),
                'nom':          serializers.CharField(),
                'prenom':       serializers.CharField(),
                'email':        serializers.EmailField(),
                'telephone':    serializers.CharField(),
                'adresse':      serializers.CharField(),
                'pays':         serializers.CharField(),
                'date_creation': serializers.DateTimeField(),
            }
        ),
    }
)

UPDATE_PROFIL_REQUEST_EXAMPLE = OpenApiExample(
    name='Mise à jour du profil client',
    value={
        "telephone": "+237677889900",
        "adresse": "Nouvelle adresse, Bonamoussadi, Douala",
        "pays": "Cameroun"
    },
    request_only=True,
)

UPDATE_PROFIL_SUCCESS_EXAMPLE = OpenApiExample(
    name='Profil mis à jour',
    value={
        "success": True,
        "message": "Profil mis à jour avec succès.",
        "user": {
            "id": 5,
            "nom": "Foulefack",
            "prenom": "Danielle",
            "email": "danielle@client.cm",
            "telephone": "+237677889900",
            "adresse": "Nouvelle adresse, Bonamoussadi, Douala",
            "pays": "Cameroun",
            "date_creation": "2025-09-01T08:30:00Z"
        }
    },
    response_only=True,
    status_codes=['200'],
)

UPDATE_PROFIL_FORBIDDEN_EXAMPLE = OpenApiExample(
    name='Accès refusé (rôle non-client)',
    value={"detail": "Seul le client peut modifier son propre profil."},
    response_only=True,
    status_codes=['403'],
)


# ─────────────────────────────────────────────────────────────────────────────
#  Changement de mot de passe — Client uniquement
# ─────────────────────────────────────────────────────────────────────────────

ChangePasswordSuccessSchema = inline_serializer(
    name='ChangePasswordSuccess',
    fields={
        'success': serializers.BooleanField(default=True),
        'message': serializers.CharField(default="Mot de passe modifié avec succès."),
    }
)

CHANGE_PASSWORD_REQUEST_EXAMPLE = OpenApiExample(
    name='Changement de mot de passe',
    value={
        "ancien_password": "MonPass2025!",
        "nouveau_password": "NouveauPass2026!",
        "nouveau_password2": "NouveauPass2026!"
    },
    request_only=True,
)

CHANGE_PASSWORD_SUCCESS_EXAMPLE = OpenApiExample(
    name='Mot de passe changé',
    value={"success": True, "message": "Mot de passe modifié avec succès."},
    response_only=True,
    status_codes=['200'],
)

CHANGE_PASSWORD_ERROR_EXAMPLE = OpenApiExample(
    name='Ancien mot de passe incorrect',
    value={
        "success": False,
        "errors": {"ancien_password": ["Ancien mot de passe incorrect."]}
    },
    response_only=True,
    status_codes=['400'],
)


# ─────────────────────────────────────────────────────────────────────────────
#  Liste des utilisateurs
# ─────────────────────────────────────────────────────────────────────────────

UtilisateurListItemSchema = inline_serializer(
    name='UtilisateurListItem',
    fields={
        'id':           serializers.IntegerField(),
        'nom':          serializers.CharField(),
        'prenom':       serializers.CharField(),
        'nom_complet':  serializers.CharField(),
        'email':        serializers.EmailField(),
        'role':         serializers.ChoiceField(choices=['admin', 'gestionnaire', 'client']),
        'est_active':   serializers.BooleanField(),
        'date_creation': serializers.DateTimeField(),
    }
)

ClientListItemSchema = inline_serializer(
    name='ClientListItem',
    fields={
        'id':           serializers.IntegerField(),
        'nom':          serializers.CharField(),
        'prenom':       serializers.CharField(),
        'nom_complet':  serializers.CharField(),
        'email':        serializers.EmailField(),
        'telephone':    serializers.CharField(),
        'pays':         serializers.CharField(),
        'adresse':      serializers.CharField(),
        'est_active':   serializers.BooleanField(),
        'date_creation': serializers.DateTimeField(),
    }
)

ListeUtilisateursSuccessSchema = inline_serializer(
    name='ListeUtilisateursSuccess',
    fields={
        'success':  serializers.BooleanField(default=True),
        'count':    serializers.IntegerField(help_text="Nombre total d'utilisateurs"),
        'resultats': UtilisateurListItemSchema,
    }
)

ListeClientsSuccessSchema = inline_serializer(
    name='ListeClientsSuccess',
    fields={
        'success':   serializers.BooleanField(default=True),
        'count':     serializers.IntegerField(),
        'resultats': ClientListItemSchema,
    }
)

LISTE_UTILISATEURS_SUCCESS_EXAMPLE = OpenApiExample(
    name='Liste de tous les utilisateurs',
    value={
        "success": True,
        "count": 3,
        "resultats": [
            {"id": 1, "nom": "Tafon", "prenom": "Sylvana", "nom_complet": "Sylvana Tafon",
             "email": "sylvana@altik.cm", "role": "admin", "est_active": True,
             "date_creation": "2025-09-01T07:00:00Z"},
            {"id": 2, "nom": "Mballa", "prenom": "Eric", "nom_complet": "Eric Mballa",
             "email": "eric@skybridge.cm", "role": "gestionnaire", "est_active": True,
             "date_creation": "2025-09-01T10:00:00Z"},
            {"id": 3, "nom": "Foulefack", "prenom": "Danielle", "nom_complet": "Danielle Foulefack",
             "email": "danielle@client.cm", "role": "client", "est_active": False,
             "date_creation": "2025-09-02T08:00:00Z"},
        ]
    },
    response_only=True,
    status_codes=['200'],
)

LISTE_CLIENTS_SUCCESS_EXAMPLE = OpenApiExample(
    name='Liste des clients',
    value={
        "success": True,
        "count": 2,
        "resultats": [
            {"id": 3, "nom": "Foulefack", "prenom": "Danielle", "nom_complet": "Danielle Foulefack",
             "email": "danielle@client.cm", "telephone": "+237690123456",
             "pays": "Cameroun", "adresse": "Yaoundé", "est_active": False,
             "date_creation": "2025-09-02T08:00:00Z"},
        ]
    },
    response_only=True,
    status_codes=['200'],
)


# ─────────────────────────────────────────────────────────────────────────────
#  Toggle activation
# ─────────────────────────────────────────────────────────────────────────────

ToggleActivationSuccessSchema = inline_serializer(
    name='ToggleActivationSuccess',
    fields={
        'success':    serializers.BooleanField(default=True),
        'message':    serializers.CharField(),
        'id':         serializers.IntegerField(),
        'email':      serializers.EmailField(),
        'role':       serializers.CharField(),
        'est_active': serializers.BooleanField(),
    }
)

TOGGLE_ACTIVATION_REQUEST_EXAMPLE = OpenApiExample(
    name='Désactiver explicitement',
    value={"est_active": False},
    request_only=True,
)

TOGGLE_BASCULE_REQUEST_EXAMPLE = OpenApiExample(
    name='Bascule automatique (body vide)',
    value={},
    request_only=True,
)

TOGGLE_ACTIVATION_SUCCESS_EXAMPLE = OpenApiExample(
    name='Compte désactivé',
    value={
        "success": True,
        "message": "Le compte de Danielle Foulefack a été désactivé.",
        "id": 3,
        "email": "danielle@client.cm",
        "role": "client",
        "est_active": False,
    },
    response_only=True,
    status_codes=['200'],
)

TOGGLE_ACTIVATION_REACTIVATION_EXAMPLE = OpenApiExample(
    name='Compte réactivé',
    value={
        "success": True,
        "message": "Le compte de Eric Mballa a été activé.",
        "id": 2,
        "email": "eric@skybridge.cm",
        "role": "gestionnaire",
        "est_active": True,
    },
    response_only=True,
    status_codes=['200'],
)

TOGGLE_SELF_ERROR_EXAMPLE = OpenApiExample(
    name='Auto-désactivation refusée',
    value={"success": False, "message": "Vous ne pouvez pas désactiver votre propre compte."},
    response_only=True,
    status_codes=['400'],
)

TOGGLE_ADMIN_ERROR_EXAMPLE = OpenApiExample(
    name='Désactivation d\'un admin refusée',
    value={"success": False, "message": "Il est interdit de désactiver un compte Administrateur."},
    response_only=True,
    status_codes=['403'],
)
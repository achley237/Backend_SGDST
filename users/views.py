from rest_framework              import status
from rest_framework.views        import APIView
from rest_framework.response     import Response
from rest_framework.permissions  import IsAuthenticated, AllowAny
from rest_framework_simplejwt.tokens import RefreshToken
from drf_spectacular.utils import extend_schema, OpenApiResponse, inline_serializer
from rest_framework import serializers as drf_serializers
from django.db.models import Q
from rest_framework.parsers import MultiPartParser, FormParser


from .serializers import (
    RegisterClientSerializer,
    RegisterGestionnaireSerializer,
    RegisterAdministrateurSerializer,
    LoginSerializer,
    UpdateProfilClientSerializer,
    ChangePasswordSerializer,
    UtilisateurListSerializer,
    ClientListSerializer,
    GestionnaireListSerializer,
    ToggleActivationSerializer,
    PhotoProfilSerializer,
)
from .services import generer_tokens, get_profil_serialise, url_redirection_par_role
from .permissions import IsAdmin, IsClientOwner, IsAdminOrGestionnaire
from .schemas import (
    RegisterClientSuccessSchema, ErrorSchema,
    REGISTER_CLIENT_REQUEST_EXAMPLE, REGISTER_CLIENT_SUCCESS_EXAMPLE, REGISTER_CLIENT_ERROR_EXAMPLE,
    RegisterStaffSuccessSchema,
    REGISTER_GESTIONNAIRE_REQUEST_EXAMPLE, REGISTER_GESTIONNAIRE_SUCCESS_EXAMPLE,
    REGISTER_ADMIN_REQUEST_EXAMPLE, REGISTER_ADMIN_SUCCESS_EXAMPLE,
    LoginSuccessSchema, LOGIN_REQUEST_EXAMPLE, LOGIN_SUCCESS_EXAMPLE, LOGIN_ERROR_EXAMPLE,
    LogoutSuccessSchema, ErrorMessageSchema, LOGOUT_REQUEST_EXAMPLE, LOGOUT_SUCCESS_EXAMPLE,
    MeSuccessSchema, ME_SUCCESS_EXAMPLE, UNAUTHORIZED_EXAMPLE, FORBIDDEN_EXAMPLE,
    UpdateProfilSuccessSchema, UPDATE_PROFIL_REQUEST_EXAMPLE, UPDATE_PROFIL_SUCCESS_EXAMPLE,
    UPDATE_PROFIL_FORBIDDEN_EXAMPLE,
    ChangePasswordSuccessSchema, CHANGE_PASSWORD_REQUEST_EXAMPLE, CHANGE_PASSWORD_SUCCESS_EXAMPLE,
    CHANGE_PASSWORD_ERROR_EXAMPLE,
    ListeUtilisateursSuccessSchema, ListeClientsSuccessSchema,
    LISTE_UTILISATEURS_SUCCESS_EXAMPLE, LISTE_CLIENTS_SUCCESS_EXAMPLE,
    ToggleActivationSuccessSchema,
    TOGGLE_ACTIVATION_REQUEST_EXAMPLE, TOGGLE_BASCULE_REQUEST_EXAMPLE,
    TOGGLE_ACTIVATION_SUCCESS_EXAMPLE, TOGGLE_ACTIVATION_REACTIVATION_EXAMPLE,
    TOGGLE_SELF_ERROR_EXAMPLE, TOGGLE_ADMIN_ERROR_EXAMPLE,
)


# ═══════════════════════════════════════════════════════════════════
#  REGISTER — Client  (accès public : AllowAny)
# ═══════════════════════════════════════════════════════════════════
class RegisterClientView(APIView):
    """
    Inscription d'un nouveau client.
    Accès : public (aucune authentification requise).
    """
    permission_classes = [AllowAny]

    @extend_schema(
        tags=['Authentification'],
        summary="Inscription d'un client",
        description=(
            "Crée un nouveau compte Client et retourne directement les tokens JWT "
            "(le client est connecté automatiquement après inscription)."
        ),
        request=RegisterClientSerializer,
        responses={
            201: OpenApiResponse(response=RegisterClientSuccessSchema, description="Compte créé avec succès"),
            400: OpenApiResponse(response=ErrorSchema, description="Données invalides ou email déjà utilisé"),
        },
        examples=[REGISTER_CLIENT_REQUEST_EXAMPLE, REGISTER_CLIENT_SUCCESS_EXAMPLE, REGISTER_CLIENT_ERROR_EXAMPLE],
    )
    def post(self, request):
        serializer = RegisterClientSerializer(data=request.data)

        if not serializer.is_valid():
            return Response(
                {"success": False, "errors": serializer.errors},
                status=status.HTTP_400_BAD_REQUEST
            )

        client = serializer.save()
        tokens = generer_tokens(client)

        return Response(
            {
                "success": True,
                "message": "Compte client créé avec succès.",
                "user":    get_profil_serialise(client),
                "tokens":  tokens,
                "redirect": url_redirection_par_role(client.role),
            },
            status=status.HTTP_201_CREATED
        )


# ═══════════════════════════════════════════════════════════════════
#  REGISTER — Gestionnaire  (réservé Admin)
# ═══════════════════════════════════════════════════════════════════
class RegisterGestionnaireView(APIView):
    """
    Création d'un compte Gestionnaire par un Administrateur.
    Accès : authentifié + rôle admin uniquement.
    """
    permission_classes = [IsAuthenticated, IsAdmin]

    @extend_schema(
        tags=['Authentification'],
        summary="Création d'un compte Gestionnaire (Admin uniquement)",
        description=(
            "Permet à un Administrateur de créer un compte Gestionnaire. "
            "Nécessite un access token avec le rôle 'admin' dans le header Authorization."
        ),
        request=RegisterGestionnaireSerializer,
        responses={
            201: OpenApiResponse(response=RegisterStaffSuccessSchema, description="Gestionnaire créé"),
            400: OpenApiResponse(response=ErrorSchema, description="Données invalides"),
            401: OpenApiResponse(description="Non authentifié", examples=[UNAUTHORIZED_EXAMPLE]),
            403: OpenApiResponse(description="Accès refusé (rôle insuffisant)", examples=[FORBIDDEN_EXAMPLE]),
        },
        examples=[REGISTER_GESTIONNAIRE_REQUEST_EXAMPLE, REGISTER_GESTIONNAIRE_SUCCESS_EXAMPLE],
    )
    def post(self, request):
        serializer = RegisterGestionnaireSerializer(data=request.data)

        if not serializer.is_valid():
            return Response(
                {"success": False, "errors": serializer.errors},
                status=status.HTTP_400_BAD_REQUEST
            )

        gestionnaire = serializer.save()

        return Response(
            {
                "success": True,
                "message": f"Compte gestionnaire créé pour {gestionnaire.nom_complet}.",
                "user":    get_profil_serialise(gestionnaire),
            },
            status=status.HTTP_201_CREATED
        )


# ═══════════════════════════════════════════════════════════════════
#  REGISTER — Administrateur  (réservé Admin)
# ═══════════════════════════════════════════════════════════════════
class RegisterAdministrateurView(APIView):
    """
    Création d'un compte Administrateur (uniquement par un Admin existant).
    Accès : authentifié + rôle admin uniquement.
    """
    permission_classes = [IsAuthenticated, IsAdmin]

    @extend_schema(
        tags=['Authentification'],
        summary="Création d'un compte Administrateur (Admin uniquement)",
        description=(
            "Permet à un Administrateur existant de créer un nouveau compte Administrateur. "
            "Le compte créé reçoit automatiquement is_staff=True et is_superuser=True."
        ),
        request=RegisterAdministrateurSerializer,
        responses={
            201: OpenApiResponse(response=RegisterStaffSuccessSchema, description="Administrateur créé"),
            400: OpenApiResponse(response=ErrorSchema, description="Données invalides"),
            401: OpenApiResponse(description="Non authentifié", examples=[UNAUTHORIZED_EXAMPLE]),
            403: OpenApiResponse(description="Accès refusé (rôle insuffisant)", examples=[FORBIDDEN_EXAMPLE]),
        },
        examples=[REGISTER_ADMIN_REQUEST_EXAMPLE, REGISTER_ADMIN_SUCCESS_EXAMPLE],
    )
    def post(self, request):
        serializer = RegisterAdministrateurSerializer(data=request.data)

        if not serializer.is_valid():
            return Response(
                {"success": False, "errors": serializer.errors},
                status=status.HTTP_400_BAD_REQUEST
            )

        admin = serializer.save()

        return Response(
            {
                "success": True,
                "message": f"Compte administrateur créé pour {admin.nom_complet}.",
                "user":    get_profil_serialise(admin),
            },
            status=status.HTTP_201_CREATED
        )


# ═══════════════════════════════════════════════════════════════════
#  LOGIN — Commun à tous les rôles
# ═══════════════════════════════════════════════════════════════════
class LoginView(APIView):
    """
    Connexion unifiée pour Admin, Gestionnaire et Client.
    Correspond au diagramme de séquence 'Authentification – connexion'.
    """
    permission_classes = [AllowAny]

    @extend_schema(
        tags=['Authentification'],
        summary="Connexion (Admin / Gestionnaire / Client)",
        description=(
            "Authentifie un utilisateur via email + mot de passe et retourne les tokens JWT, "
            "son profil complet, ainsi que la route de redirection frontend correspondant à son rôle."
        ),
        request=LoginSerializer,
        responses={
            200: OpenApiResponse(response=LoginSuccessSchema, description="Connexion réussie"),
            401: OpenApiResponse(response=ErrorSchema, description="Identifiants incorrects ou compte désactivé"),
        },
        examples=[LOGIN_REQUEST_EXAMPLE, LOGIN_SUCCESS_EXAMPLE, LOGIN_ERROR_EXAMPLE],
    )
    def post(self, request):
        serializer = LoginSerializer(data=request.data, context={'request': request})

        if not serializer.is_valid():
            return Response(
                {"success": False, "errors": serializer.errors},
                status=status.HTTP_401_UNAUTHORIZED
            )

        user   = serializer.validated_data['user']
        tokens = generer_tokens(user)

        return Response(
            {
                "success":  True,
                "message":  "Connexion réussie.",
                "tokens":   tokens,
                "user":     get_profil_serialise(user),
                "redirect": url_redirection_par_role(user.role),
            },
            status=status.HTTP_200_OK
        )


# ═══════════════════════════════════════════════════════════════════
#  LOGOUT — Invalidation du refresh token
# ═══════════════════════════════════════════════════════════════════
inline_serializer_logout = inline_serializer(
    name='LogoutRequest',
    fields={'refresh': drf_serializers.CharField(help_text="Refresh token à invalider")}
)


class LogoutView(APIView):
    """
    Déconnexion : blackliste le refresh token pour l'invalider côté serveur.
    Nécessite 'rest_framework_simplejwt.token_blacklist' dans INSTALLED_APPS.
    """
    permission_classes = [IsAuthenticated]

    @extend_schema(
        tags=['Authentification'],
        summary="Déconnexion",
        description="Invalide le refresh token fourni en le plaçant en liste noire (blacklist).",
        request=inline_serializer_logout,
        responses={
            200: OpenApiResponse(response=LogoutSuccessSchema, description="Déconnexion réussie"),
            400: OpenApiResponse(response=ErrorMessageSchema, description="Token manquant ou invalide"),
            401: OpenApiResponse(description="Non authentifié", examples=[UNAUTHORIZED_EXAMPLE]),
        },
        examples=[LOGOUT_REQUEST_EXAMPLE, LOGOUT_SUCCESS_EXAMPLE],
    )
    def post(self, request):
        refresh_token = request.data.get('refresh')

        if not refresh_token:
            return Response(
                {"success": False, "message": "Le refresh token est requis."},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            token = RefreshToken(refresh_token)
            token.blacklist()
            return Response(
                {"success": True, "message": "Déconnexion réussie."},
                status=status.HTTP_200_OK
            )
        except Exception:
            return Response(
                {"success": False, "message": "Token invalide ou déjà expiré."},
                status=status.HTTP_400_BAD_REQUEST
            )


# ═══════════════════════════════════════════════════════════════════
#  ME — Profil de l'utilisateur connecté
# ═══════════════════════════════════════════════════════════════════
class MeView(APIView):
    """
    Retourne le profil complet de l'utilisateur authentifié.
    Utile pour initialiser l'état de l'app Angular/Ionic au démarrage.
    """
    permission_classes = [IsAuthenticated]

    @extend_schema(
        tags=['Authentification'],
        summary="Profil de l'utilisateur connecté",
        description="Retourne les informations du profil correspondant au token JWT fourni.",
        responses={
            200: OpenApiResponse(response=MeSuccessSchema, description="Profil récupéré"),
            401: OpenApiResponse(description="Non authentifié", examples=[UNAUTHORIZED_EXAMPLE]),
        },
        examples=[ME_SUCCESS_EXAMPLE],
    )
    def get(self, request):
        return Response(
            {
                "success": True,
                "user":    get_profil_serialise(request.user),
            },
            status=status.HTTP_200_OK
        )


# ═══════════════════════════════════════════════════════════════════
#  UPDATE PROFIL — Client uniquement (modification de SON profil)
# ═══════════════════════════════════════════════════════════════════
class UpdateProfilClientView(APIView):
    """
    Permet à un Client de modifier ses propres informations
    (nom, prenom, telephone, adresse, pays).

    RESTRICTION MÉTIER : seul le rôle 'client' peut utiliser cet endpoint,
    et uniquement sur SON PROPRE compte. Gestionnaire et Administrateur
    sont rejetés (403), même pour modifier leur propre fiche — la gestion
    de leurs comptes relève exclusivement de l'Administrateur via les
    endpoints de register.

    Méthodes :
      PATCH → mise à jour partielle (champs optionnels)
      PUT   → mise à jour complète (tous les champs requis)
    """
    permission_classes = [IsAuthenticated, IsClientOwner]

    def get_object(self):
        """Récupère l'instance Client correspondant à l'utilisateur connecté."""
        from .models import Client
        return Client.objects.get(pk=self.request.user.pk)

    @extend_schema(
        tags=['Authentification'],
        summary="Modifier mon profil (Client uniquement) — mise à jour partielle",
        description=(
            "Permet au client connecté de modifier une partie de ses informations. "
            "Seuls les champs envoyés sont mis à jour. L'email n'est pas modifiable ici."
        ),
        request=UpdateProfilClientSerializer,
        responses={
            200: OpenApiResponse(response=UpdateProfilSuccessSchema, description="Profil mis à jour"),
            400: OpenApiResponse(response=ErrorSchema, description="Données invalides"),
            401: OpenApiResponse(description="Non authentifié", examples=[UNAUTHORIZED_EXAMPLE]),
            403: OpenApiResponse(description="Réservé au client (propriétaire du profil)", examples=[UPDATE_PROFIL_FORBIDDEN_EXAMPLE]),
        },
        examples=[UPDATE_PROFIL_REQUEST_EXAMPLE, UPDATE_PROFIL_SUCCESS_EXAMPLE],
    )
    def patch(self, request):
        instance = self.get_object()
        # Vérification explicite de propriété (défense en profondeur, en plus de la permission)
        self.check_object_permissions(request, instance)

        serializer = UpdateProfilClientSerializer(instance, data=request.data, partial=True)
        if not serializer.is_valid():
            return Response(
                {"success": False, "errors": serializer.errors},
                status=status.HTTP_400_BAD_REQUEST
            )

        client = serializer.save()
        return Response(
            {
                "success": True,
                "message": "Profil mis à jour avec succès.",
                "user":    get_profil_serialise(client),
            },
            status=status.HTTP_200_OK
        )

    @extend_schema(
        tags=['Authentification'],
        summary="Modifier mon profil (Client uniquement) — mise à jour complète",
        description="Identique à PATCH mais tous les champs sont requis (remplacement complet).",
        request=UpdateProfilClientSerializer,
        responses={
            200: OpenApiResponse(response=UpdateProfilSuccessSchema, description="Profil mis à jour"),
            400: OpenApiResponse(response=ErrorSchema, description="Données invalides"),
            401: OpenApiResponse(description="Non authentifié", examples=[UNAUTHORIZED_EXAMPLE]),
            403: OpenApiResponse(description="Réservé au client (propriétaire du profil)", examples=[UPDATE_PROFIL_FORBIDDEN_EXAMPLE]),
        },
        examples=[UPDATE_PROFIL_REQUEST_EXAMPLE, UPDATE_PROFIL_SUCCESS_EXAMPLE],
    )
    def put(self, request):
        instance = self.get_object()
        self.check_object_permissions(request, instance)

        serializer = UpdateProfilClientSerializer(instance, data=request.data, partial=False)
        if not serializer.is_valid():
            return Response(
                {"success": False, "errors": serializer.errors},
                status=status.HTTP_400_BAD_REQUEST
            )

        client = serializer.save()
        return Response(
            {
                "success": True,
                "message": "Profil mis à jour avec succès.",
                "user":    get_profil_serialise(client),
            },
            status=status.HTTP_200_OK
        )


# ═══════════════════════════════════════════════════════════════════
#  CHANGE PASSWORD — Client uniquement (modification de SON mot de passe)
# ═══════════════════════════════════════════════════════════════════
class ChangePasswordClientView(APIView):
    """
    Permet à un Client de modifier son propre mot de passe.
    Nécessite la saisie de l'ancien mot de passe pour confirmation.

    RESTRICTION MÉTIER : réservé au rôle 'client', identique à UpdateProfilClientView.
    """
    permission_classes = [IsAuthenticated, IsClientOwner]

    def get_object(self):
        from .models import Client
        return Client.objects.get(pk=self.request.user.pk)

    @extend_schema(
        tags=['Authentification'],
        summary="Changer mon mot de passe (Client uniquement)",
        description="Le client doit fournir son ancien mot de passe pour confirmer le changement.",
        request=ChangePasswordSerializer,
        responses={
            200: OpenApiResponse(response=ChangePasswordSuccessSchema, description="Mot de passe modifié"),
            400: OpenApiResponse(response=ErrorSchema, description="Ancien mot de passe incorrect ou confirmation invalide"),
            401: OpenApiResponse(description="Non authentifié", examples=[UNAUTHORIZED_EXAMPLE]),
            403: OpenApiResponse(description="Réservé au client (propriétaire du profil)", examples=[UPDATE_PROFIL_FORBIDDEN_EXAMPLE]),
        },
        examples=[CHANGE_PASSWORD_REQUEST_EXAMPLE, CHANGE_PASSWORD_SUCCESS_EXAMPLE, CHANGE_PASSWORD_ERROR_EXAMPLE],
    )
    def post(self, request):
        instance = self.get_object()
        self.check_object_permissions(request, instance)

        serializer = ChangePasswordSerializer(data=request.data, context={'request': request})
        if not serializer.is_valid():
            return Response(
                {"success": False, "errors": serializer.errors},
                status=status.HTTP_400_BAD_REQUEST
            )

        serializer.save()
        return Response(
            {"success": True, "message": "Mot de passe modifié avec succès."},
            status=status.HTTP_200_OK
        )


# ═══════════════════════════════════════════════════════════════════
#  PHOTO DE PROFIL — tout utilisateur connecté (Client, Gestionnaire, Admin)
# ═══════════════════════════════════════════════════════════════════
class PhotoProfilView(APIView):
    """
    Upload / suppression de la photo de profil de l'utilisateur connecté.
    Ouvert à tous les rôles authentifiés — chacun ne peut modifier que SA PROPRE photo,
    puisque l'opération se fait toujours sur request.user.
    """
    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser]

    @extend_schema(
        tags=['Authentification'],
        summary="Uploader ma photo de profil",
        description="Remplace la photo de profil de l'utilisateur connecté (multipart/form-data, champ 'photo').",
        request=PhotoProfilSerializer,
        responses={
            200: OpenApiResponse(description="Photo mise à jour"),
            400: OpenApiResponse(response=ErrorSchema, description="Fichier invalide"),
            401: OpenApiResponse(description="Non authentifié", examples=[UNAUTHORIZED_EXAMPLE]),
        },
    )
    def post(self, request):
        serializer = PhotoProfilSerializer(request.user, data=request.data, partial=True)
        if not serializer.is_valid():
            return Response(
                {"success": False, "errors": serializer.errors},
                status=status.HTTP_400_BAD_REQUEST
            )

        user = serializer.save()
        return Response(
            {
                "success":   True,
                "message":   "Photo de profil mise à jour avec succès.",
                "photo_url": user.photo_url,
            },
            status=status.HTTP_200_OK
        )

    @extend_schema(
        tags=['Authentification'],
        summary="Supprimer ma photo de profil",
        description="Retire la photo de profil de l'utilisateur connecté (retour à l'avatar par initiales).",
        responses={
            200: OpenApiResponse(description="Photo supprimée"),
            401: OpenApiResponse(description="Non authentifié", examples=[UNAUTHORIZED_EXAMPLE]),
        },
    )
    def delete(self, request):
        request.user.photo = None
        request.user.save(update_fields=['photo'])
        return Response(
            {"success": True, "message": "Photo de profil supprimée."},
            status=status.HTTP_200_OK
        )


# ═══════════════════════════════════════════════════════════════════
#  LISTE TOUS LES UTILISATEURS — Admin uniquement
# ═══════════════════════════════════════════════════════════════════
class ListeUtilisateursAdminView(APIView):
    """
    Retourne la liste complète de tous les utilisateurs du système
    (Admin + Gestionnaires + Clients), avec leur statut est_active.

    Filtres disponibles via query params :
      ?role=client              → filtre par rôle
      ?est_active=true|false    → filtre par statut d'activation
      ?search=dupont            → recherche sur nom, prénom ou email (insensible à la casse)
    """
    permission_classes = [IsAuthenticated, IsAdmin]

    @extend_schema(
        tags=['Gestion des utilisateurs'],
        summary="Liste tous les utilisateurs (Admin uniquement)",
        description=(
            "Retourne tous les utilisateurs avec leur rôle et statut d'activation. "
            "Filtres disponibles : `role`, `est_active`, `search`."
        ),
        responses={
            200: OpenApiResponse(response=ListeUtilisateursSuccessSchema, description="Liste récupérée"),
            401: OpenApiResponse(description="Non authentifié", examples=[UNAUTHORIZED_EXAMPLE]),
            403: OpenApiResponse(description="Accès refusé", examples=[FORBIDDEN_EXAMPLE]),
        },
        examples=[LISTE_UTILISATEURS_SUCCESS_EXAMPLE],
    )
    def get(self, request):
        from .models import Utilisateur

        qs = Utilisateur.objects.all().order_by('-date_creation')

        # ── Filtres ────────────────────────────────────────────────
        role = request.query_params.get('role')
        if role:
            qs = qs.filter(role=role)

        est_active = request.query_params.get('est_active')
        if est_active is not None:
            qs = qs.filter(est_active=est_active.lower() == 'true')

        search = request.query_params.get('search')
        if search:
            qs = qs.filter(
                Q(nom__icontains=search) |
                Q(prenom__icontains=search) |
                Q(email__icontains=search)
            )

        serializer = UtilisateurListSerializer(qs, many=True)
        return Response(
            {
                "success":   True,
                "count":     qs.count(),
                "resultats": serializer.data,
            },
            status=status.HTTP_200_OK
        )


# ═══════════════════════════════════════════════════════════════════
#  LISTE CLIENTS — Gestionnaire ET Admin
# ═══════════════════════════════════════════════════════════════════
class ListeClientsView(APIView):
    """
    Retourne la liste des Clients uniquement.
    Accessible au Gestionnaire (pour gérer ses dossiers) et à l'Admin.

    Filtres disponibles via query params :
      ?est_active=true|false    → filtre par statut
      ?pays=Cameroun            → filtre par pays
      ?search=dupont            → recherche sur nom, prénom ou email
    """
    permission_classes = [IsAuthenticated, IsAdminOrGestionnaire]

    @extend_schema(
        tags=['Gestion des utilisateurs'],
        summary="Liste les clients (Gestionnaire et Admin)",
        description=(
            "Retourne tous les clients avec leurs informations de contact. "
            "Filtres : `est_active`, `pays`, `search`."
        ),
        responses={
            200: OpenApiResponse(response=ListeClientsSuccessSchema, description="Liste récupérée"),
            401: OpenApiResponse(description="Non authentifié", examples=[UNAUTHORIZED_EXAMPLE]),
            403: OpenApiResponse(description="Accès refusé", examples=[FORBIDDEN_EXAMPLE]),
        },
        examples=[LISTE_CLIENTS_SUCCESS_EXAMPLE],
    )
    def get(self, request):
        from .models import Client

        qs = Client.objects.all().order_by('-date_creation')

        est_active = request.query_params.get('est_active')
        if est_active is not None:
            qs = qs.filter(est_active=est_active.lower() == 'true')

        pays = request.query_params.get('pays')
        if pays:
            qs = qs.filter(pays__icontains=pays)

        search = request.query_params.get('search')
        if search:
            qs = qs.filter(
                Q(nom__icontains=search) |
                Q(prenom__icontains=search) |
                Q(email__icontains=search)
            )

        serializer = ClientListSerializer(qs, many=True)
        return Response(
            {
                "success":   True,
                "count":     qs.count(),
                "resultats": serializer.data,
            },
            status=status.HTTP_200_OK
        )


# ═══════════════════════════════════════════════════════════════════
#  LISTE GESTIONNAIRES — Admin uniquement
# ═══════════════════════════════════════════════════════════════════
class ListeGestionnairesAdminView(APIView):
    """
    Retourne la liste des Gestionnaires uniquement.
    Accessible à l'Admin uniquement.
    """
    permission_classes = [IsAuthenticated, IsAdmin]

    @extend_schema(
        tags=['Gestion des utilisateurs'],
        summary="Liste les gestionnaires (Admin uniquement)",
        description="Retourne tous les gestionnaires avec leurs informations et statut d'activation.",
        responses={
            200: OpenApiResponse(description="Liste récupérée"),
            401: OpenApiResponse(description="Non authentifié", examples=[UNAUTHORIZED_EXAMPLE]),
            403: OpenApiResponse(description="Accès refusé", examples=[FORBIDDEN_EXAMPLE]),
        },
    )
    def get(self, request):
        from .models import Gestionnaire

        qs = Gestionnaire.objects.all().order_by('-date_creation')

        search = request.query_params.get('search')
        if search:
            qs = qs.filter(
                Q(nom__icontains=search) |
                Q(prenom__icontains=search) |
                Q(email__icontains=search)
            )

        est_active = request.query_params.get('est_active')
        if est_active is not None:
            qs = qs.filter(est_active=est_active.lower() == 'true')

        serializer = GestionnaireListSerializer(qs, many=True)
        return Response(
            {
                "success":   True,
                "count":     qs.count(),
                "resultats": serializer.data,
            },
            status=status.HTTP_200_OK
        )


# ═══════════════════════════════════════════════════════════════════
#  TOGGLE ACTIVATION — Admin (tous rôles) + Gestionnaire (Clients uniquement)
# ═══════════════════════════════════════════════════════════════════
class ToggleActivationView(APIView):
    """
    Active ou désactive un compte utilisateur.

    RÈGLES MÉTIER :
      - Un Admin peut activer/désactiver n'importe quel Client ou Gestionnaire.
      - Un Gestionnaire peut activer/désactiver UNIQUEMENT des comptes Client
        (pas d'autres Gestionnaires, pas d'Administrateurs).
      - Un Admin ne peut pas désactiver son propre compte.
      - Un compte Admin ne peut JAMAIS être désactivé, quel que soit qui fait la demande.
      - Si le body est vide, l'état est basculé automatiquement (toggle).
      - Si est_active est fourni explicitement dans le body, il est appliqué tel quel.

    Un utilisateur désactivé ne peut plus se connecter (bloqué au niveau du LoginSerializer).
    """
    permission_classes = [IsAuthenticated, IsAdminOrGestionnaire]

    def get_object(self, pk: int):
        from .models import Utilisateur
        try:
            return Utilisateur.objects.get(pk=pk)
        except Utilisateur.DoesNotExist:
            return None

    @extend_schema(
        tags=['Gestion des utilisateurs'],
        summary="Activer / désactiver un compte utilisateur (Admin : tous rôles — Gestionnaire : Clients uniquement)",
        description=(
            "Bascule le statut `est_active` d'un utilisateur. "
            "Un Admin peut cibler n'importe quel Client ou Gestionnaire. "
            "Un Gestionnaire ne peut cibler que des Clients. "
            "Un Admin ne peut jamais être désactivé. "
            "Body optionnel : si `est_active` est absent, l'état actuel est inversé automatiquement."
        ),
        request=ToggleActivationSerializer,
        responses={
            200: OpenApiResponse(response=ToggleActivationSuccessSchema, description="Statut mis à jour"),
            400: OpenApiResponse(response=ErrorMessageSchema, description="Auto-désactivation refusée"),
            403: OpenApiResponse(description="Désactivation d'un Admin refusée, ou rôle cible non autorisé pour un Gestionnaire", examples=[TOGGLE_ADMIN_ERROR_EXAMPLE]),
            404: OpenApiResponse(description="Utilisateur introuvable"),
        },
        examples=[
            TOGGLE_ACTIVATION_REQUEST_EXAMPLE,
            TOGGLE_BASCULE_REQUEST_EXAMPLE,
            TOGGLE_ACTIVATION_SUCCESS_EXAMPLE,
            TOGGLE_ACTIVATION_REACTIVATION_EXAMPLE,
            TOGGLE_SELF_ERROR_EXAMPLE,
        ],
    )
    def patch(self, request, pk: int):
        from .models import Utilisateur

        cible = self.get_object(pk)
        if not cible:
            return Response(
                {"success": False, "message": f"Aucun utilisateur trouvé avec l'id {pk}."},
                status=status.HTTP_404_NOT_FOUND
            )

        # ── Règles de protection ───────────────────────────────────
        if cible.pk == request.user.pk:
            return Response(
                {"success": False, "message": "Vous ne pouvez pas désactiver votre propre compte."},
                status=status.HTTP_400_BAD_REQUEST
            )

        if cible.role == Utilisateur.Role.ADMIN:
            return Response(
                {"success": False, "message": "Il est interdit de désactiver un compte Administrateur."},
                status=status.HTTP_403_FORBIDDEN
            )

        # ── Restriction spécifique au Gestionnaire ──────────────────
        if request.user.role == Utilisateur.Role.GESTIONNAIRE and cible.role != Utilisateur.Role.CLIENT:
            return Response(
                {"success": False, "message": "Un gestionnaire ne peut modifier que des comptes Client."},
                status=status.HTTP_403_FORBIDDEN
            )

        # ── Calcul du nouvel état ──────────────────────────────────
        serializer = ToggleActivationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        if 'est_active' in serializer.validated_data:
            nouvel_etat = serializer.validated_data['est_active']
        else:
            nouvel_etat = not cible.est_active  # bascule automatique

        cible.est_active = nouvel_etat
        cible.save(update_fields=['est_active'])

        action = "activé" if nouvel_etat else "désactivé"
        return Response(
            {
                "success":    True,
                "message":    f"Le compte de {cible.nom_complet} a été {action}.",
                "id":         cible.pk,
                "email":      cible.email,
                "role":       cible.role,
                "est_active": cible.est_active,
            },
            status=status.HTTP_200_OK
        )
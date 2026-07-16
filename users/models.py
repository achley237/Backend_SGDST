from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.db import models
from cloudinary.models import CloudinaryField


class UserManager(BaseUserManager):
    def create_user(self, email, password=None, **extra_fields):
        if not email:
            raise ValueError("L'email est obligatoire")
        email = self.normalize_email(email)
        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault('role', Utilisateur.Role.ADMIN)
        extra_fields.setdefault('is_staff', True)
        extra_fields.setdefault('is_superuser', True)
        extra_fields.setdefault('est_active', True)
        return self.create_user(email, password, **extra_fields)


class Utilisateur(AbstractBaseUser, PermissionsMixin):
    class Role(models.TextChoices):
        ADMIN        = 'admin',        'Administrateur'
        GESTIONNAIRE = 'gestionnaire', 'Gestionnaire'
        CLIENT       = 'client',       'Client'

    nom      = models.CharField(max_length=100)
    prenom   = models.CharField(max_length=100)
    email    = models.EmailField(max_length=150, unique=True)
    role     = models.CharField(max_length=20, choices=Role.choices, default=Role.CLIENT)
    photo    = CloudinaryField('image', blank=True, null=True, folder='sgdst/profils')
    est_active    = models.BooleanField(default=True)
    is_staff      = models.BooleanField(default=False)
    date_creation = models.DateTimeField(auto_now_add=True)

    objects = UserManager()

    USERNAME_FIELD  = 'email'
    REQUIRED_FIELDS = ['nom', 'prenom', 'role']

    class Meta:
        verbose_name         = 'Utilisateur'
        verbose_name_plural  = 'Utilisateurs'
        ordering             = ['-date_creation']

    def __str__(self):
        return f"{self.prenom} {self.nom} ({self.role})"

    @property
    def nom_complet(self):
        return f"{self.prenom} {self.nom}"

    @property
    def photo_url(self):
        return self.photo.url if self.photo else None


# ---------------------------------------------------------------------------
# Proxy / profil — héritage via OneToOne pour garder une seule table users
# ---------------------------------------------------------------------------

class ClientManager(BaseUserManager):
    def get_queryset(self):
        return super().get_queryset().filter(role=Utilisateur.Role.CLIENT)


class Client(Utilisateur):
    """
    Profil étendu pour les clients.
    Hérite d'Utilisateur via multi-table inheritance.
    """
    telephone = models.CharField(max_length=20)
    adresse   = models.CharField(max_length=120, blank=True, default='')
    pays      = models.CharField(max_length=100)

    objects = ClientManager()

    class Meta:
        verbose_name        = 'Client'
        verbose_name_plural = 'Clients'

    def save(self, *args, **kwargs):
        self.role = Utilisateur.Role.CLIENT
        super().save(*args, **kwargs)

    def __str__(self):
        return f"Client : {self.nom_complet}"


class GestionnaireManager(BaseUserManager):
    def get_queryset(self):
        return super().get_queryset().filter(role=Utilisateur.Role.GESTIONNAIRE)


class Gestionnaire(Utilisateur):
    """
    Profil étendu pour les gestionnaires d'opérations.
    """
    telephone = models.CharField(max_length=20, blank=True, default='')

    objects = GestionnaireManager()

    class Meta:
        verbose_name        = 'Gestionnaire'
        verbose_name_plural = 'Gestionnaires'

    def save(self, *args, **kwargs):
        self.role = Utilisateur.Role.GESTIONNAIRE
        super().save(*args, **kwargs)

    def __str__(self):
        return f"Gestionnaire : {self.nom_complet}"


class AdministrateurManager(BaseUserManager):
    def get_queryset(self):
        return super().get_queryset().filter(role=Utilisateur.Role.ADMIN)


class Administrateur(Utilisateur):
    """
    Proxy admin — accès complet au système.
    Les booléens creer_compte / configurer représentent les permissions métier.
    """
    creer_compte = models.BooleanField(default=True)
    configurer   = models.BooleanField(default=True)

    objects = AdministrateurManager()

    class Meta:
        verbose_name        = 'Administrateur'
        verbose_name_plural = 'Administrateurs'

    def save(self, *args, **kwargs):
        self.role       = Utilisateur.Role.ADMIN
        self.is_staff   = True
        self.is_superuser = True
        super().save(*args, **kwargs)

    def __str__(self):
        return f"Admin : {self.nom_complet}"
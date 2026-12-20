from django.db import models
from django.contrib.auth.models import AbstractUser, UserManager


class CustomUserManager(UserManager):

    def _create_user(self, email, password, **extra_fields):
        if not email:
            raise ValueError("The given email must be set")
        if not password:
            raise ValueError("The password must be set")

        email = self.normalize_email(email)
        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_user(self, email, password, **extra_fields):
        extra_fields.setdefault("is_staff", False)
        extra_fields.setdefault("is_superuser", False)
        return self._create_user(email, password, **extra_fields)

    def create_superuser(self, email, password, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)

        if extra_fields.get("is_staff") is not True:
            raise ValueError("Superuser must have is_staff=True.")
        if extra_fields.get("is_superuser") is not True:
            raise ValueError("Superuser must have is_superuser=True.")

        return self._create_user(email, password, **extra_fields)


class User(AbstractUser):
    username       = models.CharField(max_length=50, unique=True, null=True, blank=True, verbose_name="Usuário")
    email          = models.EmailField(max_length=100, unique=True, verbose_name="E-mail")
    cpf            = models.CharField(max_length=20, unique=True, null=True, blank=True, verbose_name="CPF")
    phone_number   = models.CharField(max_length=20, null=True, blank=True, verbose_name="Telefone")
    birth_date     = models.DateField(null=True, blank=True, verbose_name="Data de Nascimento")
    postal_code    = models.CharField(max_length=10, null=True, blank=True, verbose_name="Cep")
    state          = models.CharField(max_length=50, null=True, blank=True, verbose_name="Estado")
    city           = models.CharField(max_length=50, null=True, blank=True, verbose_name="Cidade")
    neighborhood   = models.CharField(max_length=100, null=True, blank=True, verbose_name="Bairro")
    street         = models.CharField(max_length=100, null=True, blank=True, verbose_name="Rua")
    address_number = models.CharField(max_length=10, null=True, blank=True, verbose_name="Número")

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []
    objects = CustomUserManager()

    def __str__(self):
        return self.email

    def clean(self):
        super().clean()
        self.username = (self.username or "").strip().lower() or None
        self.email = (self.email or "").strip().lower() or None
        self.cpf = (self.cpf or "").strip() or None

    def save(self, *args, **kwargs):
        self.username = (self.username or "").strip().lower() or None
        self.email = (self.email or "").strip().lower() or None
        self.cpf = (self.cpf or "").strip() or None
        super().save(*args, **kwargs)

from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from apps.core.phone import normalize_bd_phone


class UserManager(BaseUserManager):
    use_in_migrations = True

    def create_user(self, phone, name="", password=None, **extra):
        user = self.model(phone=normalize_bd_phone(phone), name=name, **extra)
        # Django stores an unusable password when this is None.
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, phone, name, password=None, **extra):
        extra.update(is_staff=True, is_superuser=True)
        return self.create_user(phone, name, password, **extra)

    def get_by_natural_key(self, username):
        try:
            return self.get(phone=normalize_bd_phone(username))
        except ValidationError:
            raise self.model.DoesNotExist from None


class User(AbstractBaseUser, PermissionsMixin):
    phone = models.CharField(_("mobile number"), max_length=14, unique=True)
    name = models.CharField(_("name"), max_length=150, blank=True)
    email = models.EmailField(_("email"), blank=True)
    is_staff = models.BooleanField(_("staff status"), default=False)
    is_active = models.BooleanField(_("active"), default=True)
    date_joined = models.DateTimeField(_("date joined"), default=timezone.now)

    objects = UserManager()

    USERNAME_FIELD = "phone"
    EMAIL_FIELD = "email"
    REQUIRED_FIELDS = ["name"]

    class Meta:
        verbose_name = _("user")
        verbose_name_plural = _("users")

    def __str__(self):
        return f"{self.name} ({self.phone})" if self.name else self.phone

    def clean(self):
        super().clean()
        try:
            self.phone = normalize_bd_phone(self.phone)
        except ValidationError as exc:
            raise ValidationError({"phone": exc}) from None

    def get_short_name(self):
        return self.name or self.phone


class StaffScope(models.Model):
    """The cities and hubs a staff user may see. No scope means no locations."""

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="scope")
    cities = models.ManyToManyField("core.City", blank=True, related_name="+")
    hubs = models.ManyToManyField(
        "core.Hub", blank=True, related_name="+", verbose_name=_("vendors")
    )
    all_locations = models.BooleanField(_("all locations"), default=False)

    def __str__(self):
        return f"Scope of {self.user}"

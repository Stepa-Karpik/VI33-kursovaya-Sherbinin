from django.contrib.auth.models import AbstractUser
from django.db import models
from django.db.models.functions import Lower


class User(AbstractUser):
    class Role(models.TextChoices):
        CLIENT = "client", "Клиент"
        ADMIN = "admin", "Администратор"
        COURIER = "courier", "Курьер"

    email = models.EmailField(unique=True)
    role = models.CharField(max_length=12, choices=Role, default=Role.CLIENT)
    phone = models.CharField(max_length=24, blank=True)
    address = models.CharField(max_length=250, blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(Lower("email"), name="email_casefold")]

    @property
    def title(self):
        return self.get_full_name() or self.email

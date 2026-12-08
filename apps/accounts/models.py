from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    phone = models.CharField(max_length=30, blank=True)
    job_title = models.CharField(max_length=120, blank=True)
    avatar = models.ImageField(upload_to="users/avatars/", blank=True, null=True)

    class Meta:
        verbose_name = "usuario"
        verbose_name_plural = "usuarios"


from django.db import models
from django.conf import settings


# ==========================================
# MODEL 1 : INSTITUTION
# ==========================================

class Institution(models.Model):

    class InstitutionType(models.TextChoices):
        UNIVERSITY = "UNIVERSITY", "Université"
        FACULTY = "FACULTY", "Faculté"
        DEPARTMENT = "DEPARTMENT", "Département"
        LABORATORY = "LABORATORY", "Laboratoire"
        EXTERNAL = "EXTERNAL", "Institution externe"

    name = models.CharField(max_length=255)

    type = models.CharField(
        max_length=20,
        choices=InstitutionType.choices
    )

    country = models.CharField(
        max_length=100,
        default="Algérie"
    )

    parent = models.ForeignKey(
        "self",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="children"
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    class Meta:
        ordering = ["name"]
        verbose_name = "Institution"
        verbose_name_plural = "Institutions"

    def __str__(self):
        return self.name


# ==========================================
# MODEL 2 : USER PROFILE
# ==========================================

class UserProfile(models.Model):

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="profile"
    )

    institution = models.ForeignKey(
        Institution,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="members"
    )

    is_external = models.BooleanField(
        default=False
    )

    phone = models.CharField(
        max_length=30,
        blank=True,
        default=""
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    updated_at = models.DateTimeField(
        auto_now=True
    )

    class Meta:
        verbose_name = "User Profile"
        verbose_name_plural = "User Profiles"

    def __str__(self):
        return self.user.get_full_name() or self.user.username

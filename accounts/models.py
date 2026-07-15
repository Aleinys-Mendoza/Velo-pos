from django.db import models
from django.contrib.auth.models import AbstractUser
from django.utils import timezone
from datetime import timedelta

class Company(models.Model):
    name = models.CharField(max_length=255, verbose_name="Nombre de la Empresa")
    tax_id = models.CharField(max_length=50, unique=True, verbose_name="Identificación Fiscal (RUT/RFC/NIT)")
    phone = models.CharField(max_length=50, blank=True, verbose_name="Teléfono")
    address = models.TextField(blank=True, verbose_name="Dirección")
    is_demo = models.BooleanField(default=False, verbose_name="Es empresa demo")
    demo_expires_at = models.DateTimeField(null=True, blank=True, verbose_name="Demo expira el")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Empresa"
        verbose_name_plural = "Empresas"

    def __str__(self):
        tag = " [DEMO]" if self.is_demo else ""
        return f"{self.name}{tag}"

    @property
    def is_expired(self):
        if not self.is_demo or not self.demo_expires_at:
            return False
        return timezone.now() > self.demo_expires_at

    @property
    def days_until_expiry(self):
        if not self.is_demo or not self.demo_expires_at:
            return None
        delta = self.demo_expires_at - timezone.now()
        return max(delta.days, 0)

class Branch(models.Model):
    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name="branches", verbose_name="Empresa")
    name = models.CharField(max_length=255, verbose_name="Nombre de la Sucursal")
    phone = models.CharField(max_length=50, blank=True, verbose_name="Teléfono")
    address = models.TextField(blank=True, verbose_name="Dirección")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Sucursal"
        verbose_name_plural = "Sucursales"

    def __str__(self):
        return f"{self.name} - {self.company.name}"

class Permission(models.Model):
    codename = models.CharField(max_length=100, unique=True, verbose_name="Código del Permiso")
    name = models.CharField(max_length=255, verbose_name="Nombre del Permiso")
    description = models.TextField(blank=True, verbose_name="Descripción")

    class Meta:
        verbose_name = "Permiso"
        verbose_name_plural = "Permisos"

    def __str__(self):
        return self.name

class Role(models.Model):
    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name="roles", verbose_name="Empresa")
    name = models.CharField(max_length=100, verbose_name="Nombre del Rol")
    permissions = models.ManyToManyField(Permission, related_name="roles", verbose_name="Permisos")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Rol"
        verbose_name_plural = "Roles"
        unique_together = ('company', 'name')

    def __str__(self):
        return f"{self.name} ({self.company.name})"

class CustomUser(AbstractUser):
    branch = models.ForeignKey(Branch, on_delete=models.SET_NULL, null=True, blank=True, related_name="users", verbose_name="Sucursal")
    role = models.ForeignKey(Role, on_delete=models.SET_NULL, null=True, blank=True, related_name="users", verbose_name="Rol")
    phone = models.CharField(max_length=50, blank=True, verbose_name="Teléfono")
    is_demo = models.BooleanField(default=False, verbose_name="Usuario de demo")

    class Meta:
        verbose_name = "Usuario"
        verbose_name_plural = "Usuarios"

    def has_permission(self, codename):
        if self.is_superuser:
            return True
        if not self.role:
            return False
        return self.role.permissions.filter(codename=codename).exists()

    @property
    def company(self):
        if self.branch:
            return self.branch.company
        if self.role:
            return self.role.company
        return None

class UserActivityLog(models.Model):
    user = models.ForeignKey(CustomUser, on_delete=models.SET_NULL, null=True, related_name="logs", verbose_name="Usuario")
    action = models.CharField(max_length=255, verbose_name="Acción Realizada")
    ip_address = models.GenericIPAddressField(null=True, blank=True, verbose_name="Dirección IP")
    timestamp = models.DateTimeField(auto_now_add=True, verbose_name="Fecha y Hora")

    class Meta:
        verbose_name = "Log de Actividad"
        verbose_name_plural = "Logs de Actividad"
        ordering = ['-timestamp']

    def __str__(self):
        return f"{self.user.username if self.user else 'System'} - {self.action} @ {self.timestamp}"

from django.db import models
from accounts.models import Branch, CustomUser

class CashRegister(models.Model):
    branch = models.ForeignKey(Branch, on_delete=models.CASCADE, related_name="registers", verbose_name="Sucursal")
    name = models.CharField(max_length=150, verbose_name="Nombre de la Caja")
    is_active = models.BooleanField(default=True, verbose_name="Activa")

    class Meta:
        verbose_name = "Caja"
        verbose_name_plural = "Cajas"
        unique_together = ('branch', 'name')

    def __str__(self):
        return f"{self.name} ({self.branch.name})"

class CashSession(models.Model):
    STATUS_CHOICES = [
        ('OPEN', 'Abierta'),
        ('CLOSED', 'Cerrada'),
    ]

    cash_register = models.ForeignKey(CashRegister, on_delete=models.CASCADE, related_name="sessions", verbose_name="Caja")
    user = models.ForeignKey(CustomUser, on_delete=models.CASCADE, related_name="cash_sessions", verbose_name="Usuario responsable")
    opened_at = models.DateTimeField(auto_now_add=True, verbose_name="Fecha Apertura")
    closed_at = models.DateTimeField(null=True, blank=True, verbose_name="Fecha Cierre")
    initial_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0.00, verbose_name="Monto Inicial")
    expected_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0.00, verbose_name="Monto Esperado")
    counted_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0.00, verbose_name="Monto Contado")
    difference = models.DecimalField(max_digits=12, decimal_places=2, default=0.00, verbose_name="Diferencia")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='OPEN', verbose_name="Estado")

    class Meta:
        verbose_name = "Sesión de Caja"
        verbose_name_plural = "Sesiones de Caja"
        ordering = ['-opened_at']

    def __str__(self):
        return f"Caja: {self.cash_register.name} - Usuario: {self.user.username} ({self.status}) @ {self.opened_at}"

class CashMovement(models.Model):
    MOVEMENT_TYPES = [
        ('IN', 'Ingreso Directo'),
        ('OUT', 'Egreso/Retiro'),
    ]

    cash_session = models.ForeignKey(CashSession, on_delete=models.CASCADE, related_name="movements", verbose_name="Sesión de Caja")
    movement_type = models.CharField(max_length=10, choices=MOVEMENT_TYPES, verbose_name="Tipo de Movimiento")
    amount = models.DecimalField(max_digits=12, decimal_places=2, verbose_name="Monto")
    reason = models.TextField(verbose_name="Motivo")
    user = models.ForeignKey(CustomUser, on_delete=models.SET_NULL, null=True, verbose_name="Responsable")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Fecha")

    class Meta:
        verbose_name = "Movimiento de Caja"
        verbose_name_plural = "Movimientos de Caja"
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.movement_type} - {self.amount} @ Session {self.cash_session_id}"

from django.db import models
from accounts.models import Company, Branch, CustomUser
from inventory.models import Product

class Supplier(models.Model):
    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name="suppliers", verbose_name="Empresa")
    name = models.CharField(max_length=255, verbose_name="Nombre/Razón Social")
    tax_id = models.CharField(max_length=50, verbose_name="Identificación Fiscal (RUT/RFC/NIT)")
    phone = models.CharField(max_length=50, blank=True, verbose_name="Teléfono")
    email = models.EmailField(blank=True, verbose_name="Correo Electrónico")
    address = models.TextField(blank=True, verbose_name="Dirección")
    is_active = models.BooleanField(default=True, verbose_name="Activo")

    class Meta:
        verbose_name = "Proveedor"
        verbose_name_plural = "Proveedores"
        unique_together = ('company', 'tax_id')

    def __str__(self):
        return f"{self.name} ({self.company.name})"

class Purchase(models.Model):
    branch = models.ForeignKey(Branch, on_delete=models.CASCADE, related_name="purchases", verbose_name="Sucursal")
    supplier = models.ForeignKey(Supplier, on_delete=models.CASCADE, related_name="purchases", verbose_name="Proveedor")
    user = models.ForeignKey(CustomUser, on_delete=models.SET_NULL, null=True, verbose_name="Responsable")
    total = models.DecimalField(max_digits=12, decimal_places=2, default=0.00, verbose_name="Total")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Fecha")

    class Meta:
        verbose_name = "Compra"
        verbose_name_plural = "Compras"
        ordering = ['-created_at']

    def __str__(self):
        return f"Compra #{self.id} - Proveedor: {self.supplier.name} - Total: {self.total}"

class PurchaseDetail(models.Model):
    purchase = models.ForeignKey(Purchase, on_delete=models.CASCADE, related_name="details", verbose_name="Compra")
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="purchase_details", verbose_name="Producto")
    quantity = models.IntegerField(verbose_name="Cantidad")
    unit_cost = models.DecimalField(max_digits=12, decimal_places=2, verbose_name="Costo Unitario")
    subtotal = models.DecimalField(max_digits=12, decimal_places=2, verbose_name="Subtotal")

    class Meta:
        verbose_name = "Detalle de Compra"
        verbose_name_plural = "Detalles de Compras"

    def __str__(self):
        return f"{self.product.name} ({self.quantity}) @ {self.unit_cost} - Compra #{self.purchase_id}"

from django.db import models
from accounts.models import Company, Branch, CustomUser

class Category(models.Model):
    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name="categories", verbose_name="Empresa")
    name = models.CharField(max_length=150, verbose_name="Nombre de la Categoría")
    description = models.TextField(blank=True, verbose_name="Descripción")
    is_active = models.BooleanField(default=True, verbose_name="Activo")

    class Meta:
        verbose_name = "Categoría"
        verbose_name_plural = "Categorías"
        unique_together = ('company', 'name')

    def __str__(self):
        return f"{self.name} ({self.company.name})"

class Product(models.Model):
    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name="products", verbose_name="Empresa")
    category = models.ForeignKey(Category, on_delete=models.SET_NULL, null=True, blank=True, related_name="products", verbose_name="Categoría")
    code = models.CharField(max_length=100, verbose_name="Código Interno")
    barcode = models.CharField(max_length=100, blank=True, verbose_name="Código de Barras")
    name = models.CharField(max_length=255, verbose_name="Nombre del Producto")
    description = models.TextField(blank=True, verbose_name="Descripción")
    brand = models.CharField(max_length=150, blank=True, verbose_name="Marca")
    purchase_price = models.DecimalField(max_digits=12, decimal_places=2, default=0.00, verbose_name="Precio de Compra")
    sale_price = models.DecimalField(max_digits=12, decimal_places=2, default=0.00, verbose_name="Precio de Venta")
    image = models.FileField(upload_to="products/", null=True, blank=True, verbose_name="Imagen del Producto")
    is_active = models.BooleanField(default=True, verbose_name="Activo")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Producto"
        verbose_name_plural = "Productos"
        unique_together = ('company', 'code')

    def __str__(self):
        return self.name

class InventoryStock(models.Model):
    branch = models.ForeignKey(Branch, on_delete=models.CASCADE, related_name="stocks", verbose_name="Sucursal")
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="stocks", verbose_name="Producto")
    stock = models.IntegerField(default=0, verbose_name="Stock Actual")
    min_stock = models.IntegerField(default=5, verbose_name="Stock Mínimo")

    class Meta:
        verbose_name = "Stock de Inventario"
        verbose_name_plural = "Stocks de Inventario"
        unique_together = ('branch', 'product')

    def __str__(self):
        return f"{self.product.name} @ {self.branch.name} - Stock: {self.stock}"

class StockMovement(models.Model):
    MOVEMENT_TYPES = [
        ('INPUT_PURCHASE', 'Compra (+RFID)'),
        ('OUTPUT_SALE', 'Venta (-RFID)'),
        ('ADJUSTMENT_ADD', 'Ajuste de Conteo (+)'),
        ('ADJUSTMENT_SUB', 'Ajuste de Conteo (-)'),
        ('DAMAGED', 'Producto Dañado (-)'),
    ]

    branch = models.ForeignKey(Branch, on_delete=models.CASCADE, related_name="movements", verbose_name="Sucursal")
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="movements", verbose_name="Producto")
    movement_type = models.CharField(max_length=50, choices=MOVEMENT_TYPES, verbose_name="Tipo de Movimiento")
    quantity = models.IntegerField(verbose_name="Cantidad")
    reason = models.TextField(blank=True, verbose_name="Motivo")
    user = models.ForeignKey(CustomUser, on_delete=models.SET_NULL, null=True, verbose_name="Responsable")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Fecha")

    class Meta:
        verbose_name = "Movimiento de Inventario"
        verbose_name_plural = "Movimientos de Inventario"
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.movement_type} - {self.product.name} ({self.quantity}) @ {self.branch.name}"

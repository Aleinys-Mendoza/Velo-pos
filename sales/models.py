from django.db import models
from accounts.models import Company, Branch, CustomUser
from inventory.models import Product
from cash.models import CashSession

class Customer(models.Model):
    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name="customers", verbose_name="Empresa")
    name = models.CharField(max_length=255, verbose_name="Nombre Completo/Razón Social")
    tax_id = models.CharField(max_length=50, blank=True, verbose_name="Identificación Fiscal (RUT/RFC/NIT/Cédula)")
    phone = models.CharField(max_length=50, blank=True, verbose_name="Teléfono")
    email = models.EmailField(blank=True, verbose_name="Correo Electrónico")
    address = models.TextField(blank=True, verbose_name="Dirección")
    points = models.IntegerField(default=0, verbose_name="Puntos de Fidelización")
    is_active = models.BooleanField(default=True, verbose_name="Activo")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Cliente"
        verbose_name_plural = "Clientes"

    def __str__(self):
        return f"{self.name} ({self.company.name})"

class Sale(models.Model):
    PAYMENT_STATUS_CHOICES = [
        ('PAID', 'Pagado'),
        ('PENDING_CREDIT', 'Crédito Pendiente'),
    ]

    branch = models.ForeignKey(Branch, on_delete=models.CASCADE, related_name="sales", verbose_name="Sucursal")
    customer = models.ForeignKey(Customer, on_delete=models.SET_NULL, null=True, blank=True, related_name="sales", verbose_name="Cliente")
    user = models.ForeignKey(CustomUser, on_delete=models.SET_NULL, null=True, verbose_name="Vendedor")
    cash_session = models.ForeignKey(CashSession, on_delete=models.SET_NULL, null=True, blank=True, related_name="sales", verbose_name="Sesión de Caja")
    subtotal = models.DecimalField(max_digits=12, decimal_places=2, default=0.00, verbose_name="Subtotal")
    discount = models.DecimalField(max_digits=12, decimal_places=2, default=0.00, verbose_name="Descuento")
    tax_rate = models.DecimalField(max_digits=5, decimal_places=2, default=0.00, verbose_name="Tasa de Impuesto (%)")
    tax_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0.00, verbose_name="Impuesto")
    total = models.DecimalField(max_digits=12, decimal_places=2, default=0.00, verbose_name="Total")
    payment_status = models.CharField(max_length=20, choices=PAYMENT_STATUS_CHOICES, default='PAID', verbose_name="Estado de Pago")
    invoice_email = models.EmailField(blank=True, verbose_name="Correo de Factura")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Fecha")

    class Meta:
        verbose_name = "Venta"
        verbose_name_plural = "Ventas"
        ordering = ['-created_at']

    def __str__(self):
        return f"Venta #{self.id} - Sucursal: {self.branch.name} - Total: {self.total}"

class SaleDetail(models.Model):
    sale = models.ForeignKey(Sale, on_delete=models.CASCADE, related_name="details", verbose_name="Venta")
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="sale_details", verbose_name="Producto")
    quantity = models.IntegerField(verbose_name="Cantidad")
    price = models.DecimalField(max_digits=12, decimal_places=2, verbose_name="Precio de Venta (Histórico)")
    cost = models.DecimalField(max_digits=12, decimal_places=2, verbose_name="Costo de Compra (Histórico)")
    discount = models.DecimalField(max_digits=12, decimal_places=2, default=0.00, verbose_name="Descuento")
    subtotal = models.DecimalField(max_digits=12, decimal_places=2, verbose_name="Subtotal")

    class Meta:
        verbose_name = "Detalle de Venta"
        verbose_name_plural = "Detalles de Ventas"

    @property
    def line_profit(self):
        return (self.price * self.quantity) - self.discount - (self.cost * self.quantity)

    def __str__(self):
        return f"{self.product.name} ({self.quantity}) @ {self.price} - Venta #{self.sale_id}"

class Payment(models.Model):
    PAYMENT_METHODS = [
        ('CASH', 'Efectivo'),
        ('TRANSFER', 'Transferencia Bancaria'),
        ('CARD', 'Tarjeta Débito/Crédito'),
        ('MIXED', 'Pago Mixto'),
    ]

    sale = models.ForeignKey(Sale, on_delete=models.CASCADE, related_name="payments", verbose_name="Venta")
    payment_method = models.CharField(max_length=20, choices=PAYMENT_METHODS, verbose_name="Método de Pago")
    amount = models.DecimalField(max_digits=12, decimal_places=2, verbose_name="Monto")
    reference = models.CharField(max_length=100, blank=True, verbose_name="Referencia / Transacción")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Fecha Pago")

    class Meta:
        verbose_name = "Pago"
        verbose_name_plural = "Pagos"

    def __str__(self):
        return f"{self.payment_method} - {self.amount} @ Venta #{self.sale_id}"

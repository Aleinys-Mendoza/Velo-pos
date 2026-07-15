from django.contrib import admin
from .models import Customer, Sale, SaleDetail, Payment


class SaleDetailInline(admin.TabularInline):
    model = SaleDetail
    extra = 0
    readonly_fields = ('product', 'quantity', 'price', 'cost', 'subtotal')


class PaymentInline(admin.TabularInline):
    model = Payment
    extra = 0
    readonly_fields = ('payment_method', 'amount', 'reference', 'created_at')


@admin.register(Customer)
class CustomerAdmin(admin.ModelAdmin):
    list_display = ('name', 'company', 'tax_id', 'phone', 'email', 'points', 'is_active')
    list_filter = ('company', 'is_active')
    search_fields = ('name', 'tax_id', 'email')


@admin.register(Sale)
class SaleAdmin(admin.ModelAdmin):
    list_display = ('id', 'branch', 'customer', 'user', 'total', 'payment_status', 'created_at')
    list_filter = ('branch__company', 'branch', 'payment_status', 'created_at')
    search_fields = ('customer__name', 'user__username')
    readonly_fields = ('created_at',)
    inlines = [SaleDetailInline, PaymentInline]
    ordering = ('-created_at',)


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ('sale', 'payment_method', 'amount', 'reference', 'created_at')
    list_filter = ('payment_method',)
    ordering = ('-created_at',)

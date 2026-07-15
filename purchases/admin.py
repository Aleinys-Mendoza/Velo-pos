from django.contrib import admin
from .models import Supplier, Purchase, PurchaseDetail


class PurchaseDetailInline(admin.TabularInline):
    model = PurchaseDetail
    extra = 0
    readonly_fields = ('product', 'quantity', 'unit_cost', 'subtotal')


@admin.register(Supplier)
class SupplierAdmin(admin.ModelAdmin):
    list_display = ('name', 'company', 'phone', 'email', 'is_active')
    list_filter = ('company', 'is_active')
    search_fields = ('name', 'email', 'tax_id')


@admin.register(Purchase)
class PurchaseAdmin(admin.ModelAdmin):
    list_display = ('id', 'supplier', 'branch', 'user', 'total', 'created_at')
    list_filter = ('branch__company', 'branch', 'created_at')
    search_fields = ('supplier__name', 'user__username')
    readonly_fields = ('created_at',)
    inlines = [PurchaseDetailInline]
    ordering = ('-created_at',)

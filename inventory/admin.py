from django.contrib import admin
from .models import Category, Product, InventoryStock, StockMovement


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ('name', 'company', 'is_active')
    list_filter = ('company', 'is_active')
    search_fields = ('name',)


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ('code', 'name', 'category', 'company', 'purchase_price', 'sale_price', 'is_active')
    list_filter = ('company', 'category', 'is_active')
    search_fields = ('name', 'code', 'barcode')
    ordering = ('name',)


@admin.register(InventoryStock)
class InventoryStockAdmin(admin.ModelAdmin):
    list_display = ('product', 'branch', 'stock', 'min_stock')
    list_filter = ('branch__company', 'branch')
    search_fields = ('product__name', 'branch__name')


@admin.register(StockMovement)
class StockMovementAdmin(admin.ModelAdmin):
    list_display = ('movement_type', 'product', 'branch', 'quantity', 'user', 'created_at')
    list_filter = ('branch__company', 'branch', 'movement_type')
    search_fields = ('product__name', 'reason')
    readonly_fields = ('created_at',)
    ordering = ('-created_at',)

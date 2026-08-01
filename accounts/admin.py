from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from django.utils.html import format_html, mark_safe
from django.utils import timezone
from datetime import timedelta
from .models import Company, Branch, Permission, Role, CustomUser, UserActivityLog


@admin.register(Company)
class CompanyAdmin(admin.ModelAdmin):
    list_display = ('name', 'tax_id', 'phone', 'is_demo_badge', 'demo_expires_at', 'is_expired_display', 'created_at')
    list_filter = ('is_demo',)
    search_fields = ('name', 'tax_id')
    ordering = ('name',)
    fieldsets = (
        ('Información de la Empresa', {'fields': ('name', 'tax_id', 'phone', 'address')}),
        ('Configuración de Demo', {'fields': ('is_demo', 'demo_expires_at')}),
    )

    def is_demo_badge(self, obj):
        if obj.is_demo:
            return mark_safe('<span style="background:#f59e0b;color:#fff;padding:2px 8px;border-radius:4px;font-size:11px;">DEMO</span>')
        return mark_safe('<span style="background:#10b981;color:#fff;padding:2px 8px;border-radius:4px;font-size:11px;">NORMAL</span>')
    is_demo_badge.short_description = "Tipo"

    def is_expired_display(self, obj):
        if not obj.is_demo:
            return "—"
        if obj.is_expired:
            return mark_safe('<span style="color:#dc2626;font-weight:bold;">Expirada</span>')
        days = obj.days_until_expiry
        if days is not None and days <= 5:
            return format_html('<span style="color:#f59e0b;font-weight:bold;">{} días</span>', days)
        return format_html('<span style="color:#10b981;">{} días</span>', days)
    is_expired_display.short_description = "Estado Demo"

    actions = ['seed_demo_data']

    @admin.action(description="Sembrar datos de demostración")
    def seed_demo_data(self, request, queryset):
        from inventory.models import Category, Product, InventoryStock
        from cash.models import CashRegister
        from sales.models import Customer
        from purchases.models import Supplier

        count = 0
        for company in queryset:
            if InventoryStock.objects.filter(branch__company=company).exists():
                self.message_user(request, f"'{company.name}' ya tiene datos. Saltando.", level='warning')
                continue

            branch, _ = Branch.objects.get_or_create(
                company=company,
                name="Sucursal Principal",
                defaults={'phone': company.phone, 'address': company.address}
            )

            permissions_list = [
                ('create_product', "Crear Producto", "Permite ingresar nuevos productos al catálogo global."),
                ('edit_product', "Editar Producto", "Permite modificar datos de productos existentes."),
                ('delete_product', "Desactivar Producto", "Permite desactivar lógicamente productos del catálogo."),
                ('view_reports', "Ver Reportes", "Permite visualizar el módulo de reportes y balances financieros."),
                ('open_cash_register', "Abrir Caja", "Permite aperturar turnos de caja registradora."),
                ('close_cash_register', "Cerrar Caja", "Permite efectuar cierres y arqueos de caja."),
                ('manage_users', "Administrar Usuarios", "Permite crear y editar empleados y sus permisos."),
                ('manage_purchases', "Registrar Compras", "Permite registrar compras a proveedores y sumar inventario."),
                ('use_pos', "Usar Punto de Venta", "Permite acceder al módulo de Punto de Venta (vender y emitir ticket)."),
                ('view_sales', "Ver Historial de Ventas", "Permite consultar el historial de ventas."),
                ('manage_customers', "Administrar Clientes", "Permite registrar y gestionar clientes."),
                ('view_products', "Ver Productos", "Permite consultar el catálogo de productos."),
                ('manage_stock', "Ajustar Stock", "Permite realizar ajustes de inventario."),
                ('manage_categories', "Administrar Categorías", "Permite gestionar categorías de productos."),
            ]
            db_perms = {}
            for codename, name, desc in permissions_list:
                perm, _ = Permission.objects.get_or_create(codename=codename, defaults={'name': name, 'description': desc})
                db_perms[codename] = perm

            role_owner, _ = Role.objects.get_or_create(company=company, name="Propietario Administrador")
            role_owner.permissions.set(db_perms.values())

            role_manager, _ = Role.objects.get_or_create(company=company, name="Administrador de Local")
            role_manager.permissions.set([
                db_perms['create_product'], db_perms['edit_product'],
                db_perms['open_cash_register'], db_perms['close_cash_register'],
                db_perms['manage_purchases'], db_perms['view_reports'],
                db_perms['use_pos'], db_perms['view_sales'],
                db_perms['view_products'], db_perms['manage_customers'],
                db_perms['manage_stock'], db_perms['manage_categories']
            ])

            role_cashier, _ = Role.objects.get_or_create(company=company, name="Cajero")
            role_cashier.permissions.set([db_perms['open_cash_register'], db_perms['close_cash_register']])

            CashRegister.objects.get_or_create(branch=branch, name="Caja Principal", defaults={'is_active': True})

            customer, _ = Customer.objects.get_or_create(
                company=company, tax_id="22222222",
                defaults={'name': "Cliente General", 'phone': "000-000-0000", 'email': "general@demo.com", 'address': "Ventas de mostrador"}
            )

            supplier, _ = Supplier.objects.get_or_create(
                company=company, tax_id="901.999.888-1",
                defaults={'name': "Distribuidora Demo S.A.S.", 'phone': "+57 (601) 444-0122", 'email': "ventas@demo.com", 'address': "Zona Industrial"}
            )

            cat_foods, _ = Category.objects.get_or_create(company=company, name="Alimentos", defaults={'description': "Productos de consumo alimentario."})
            cat_drinks, _ = Category.objects.get_or_create(company=company, name="Bebidas", defaults={'description': "Refrescos, jugos y aguas."})
            cat_clean, _ = Category.objects.get_or_create(company=company, name="Limpieza", defaults={'description': "Productos de aseo y limpieza."})

            demo_products = [
                ("ALM-001", "7701234567890", "Arroz Premium 1kg", cat_foods, "Diana", 3200, 4500),
                ("ALM-002", "7701234567891", "Aceite Vegetal 1L", cat_foods, "Chef", 4800, 6500),
                ("ALM-003", "7701234567892", "Azúcar Refinada 1kg", cat_foods, "Riopaila", 2800, 4000),
                ("ALM-004", "7701234567893", "Papa Criolla 1kg", cat_foods, "Local", 1500, 2800),
                ("BEB-001", "7709876543210", "Gaseosa Cola 1.5L", cat_drinks, "Coca-Cola", 3800, 5200),
                ("BEB-002", "7709876543211", "Agua Botella 600ml", cat_drinks, "Cristalina", 800, 1800),
                ("BEB-003", "7709876543212", "Jugo Natural 1L", cat_drinks, "Del Valle", 2500, 4200),
                ("LIM-001", "7705556667770", "Detergente 500ml", cat_clean, "Fabuloso", 3200, 5500),
                ("LIM-002", "7705556667771", "Jabón en Barra", cat_clean, "Las Llaves", 1200, 2200),
                ("LIM-003", "7705556667772", "Cloro 1L", cat_clean, "Tokio", 1800, 3000),
            ]

            for code, barcode, name, cat, brand, cost, price in demo_products:
                prod, _ = Product.objects.get_or_create(
                    company=company, code=code,
                    defaults={'name': name, 'barcode': barcode, 'category': cat, 'brand': brand, 'purchase_price': cost, 'sale_price': price, 'is_active': True}
                )
                InventoryStock.objects.get_or_create(branch=branch, product=prod, defaults={'stock': 50, 'min_stock': 5})

            count += 1
            self.message_user(request, f"Datos de demostración sembrados para '{company.name}'.")

        if count == 0:
            self.message_user(request, "Ninguna empresa fue procesada.", level='warning')


@admin.register(Branch)
class BranchAdmin(admin.ModelAdmin):
    list_display = ('name', 'company', 'phone', 'created_at')
    list_filter = ('company',)
    search_fields = ('name', 'company__name')
    ordering = ('company', 'name')


@admin.register(Permission)
class PermissionAdmin(admin.ModelAdmin):
    list_display = ('codename', 'name', 'description')
    search_fields = ('codename', 'name')
    ordering = ('codename',)


@admin.register(Role)
class RoleAdmin(admin.ModelAdmin):
    list_display = ('name', 'company', 'created_at')
    list_filter = ('company',)
    search_fields = ('name',)
    filter_horizontal = ('permissions',)


@admin.register(CustomUser)
class CustomUserAdmin(UserAdmin):
    list_display = ('username', 'get_full_name', 'email', 'branch', 'role', 'is_demo_badge', 'is_active', 'is_staff')
    list_filter = ('is_active', 'is_staff', 'is_demo', 'branch__company', 'role')
    search_fields = ('username', 'first_name', 'last_name', 'email')
    fieldsets = UserAdmin.fieldsets + (
        ('Información del Negocio', {'fields': ('branch', 'role', 'phone')}),
        ('Estado Demo', {'fields': ('is_demo',)}),
    )
    add_fieldsets = UserAdmin.add_fieldsets + (
        ('Información del Negocio', {'fields': ('branch', 'role', 'phone')}),
        ('Estado Demo', {'fields': ('is_demo',)}),
    )

    def is_demo_badge(self, obj):
        if obj.is_demo:
            return mark_safe('<span style="background:#f59e0b;color:#fff;padding:2px 8px;border-radius:4px;font-size:11px;">DEMO</span>')
        return "—"
    is_demo_badge.short_description = "Demo"


@admin.register(UserActivityLog)
class UserActivityLogAdmin(admin.ModelAdmin):
    list_display = ('user', 'action', 'ip_address', 'timestamp')
    list_filter = ('user',)
    search_fields = ('user__username', 'action')
    readonly_fields = ('user', 'action', 'ip_address', 'timestamp')
    ordering = ('-timestamp',)

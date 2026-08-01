import os
from django.core.management.base import BaseCommand
from django.contrib.auth import get_user_model
from accounts.models import Company, Branch, Permission, Role
from cash.models import CashRegister
from sales.models import Customer
from purchases.models import Supplier
from inventory.models import Category, Product, InventoryStock, StockMovement

User = get_user_model()

class Command(BaseCommand):
    help = "Seeds initial configuration data (Company, Branches, Roles, Permissions, Registers, and Admin User) for testing."

    def handle(self, *args, **options):
        self.stdout.write("Iniciando la siembra de datos de prueba...")

        # 1. Create Company
        company, created = Company.objects.get_or_create(
            tax_id="900.123.456-7",
            defaults={
                'name': "VelocePOS Corp S.A.S.",
                'phone': "+57 (601) 555-0199",
                'address': "Avenida Central #45-12, Bogotá, Colombia"
            }
        )
        if created:
            self.stdout.write(f"Empresa creada: {company.name}")

        # 2. Create Branches
        branch_norte, _ = Branch.objects.get_or_create(
            company=company,
            name="Sucursal Norte (Principal)",
            defaults={
                'phone': "+57 (601) 555-0200",
                'address': "Carrera 15 #120-30, Bogotá"
            }
        )
        branch_sur, _ = Branch.objects.get_or_create(
            company=company,
            name="Sucursal Sur (Outlet)",
            defaults={
                'phone': "+57 (601) 555-0300",
                'address': "Avenida Caracas #20-45, Bogotá"
            }
        )
        self.stdout.write("Sucursales Norte y Sur configuradas.")

        # 3. Create Granular Permissions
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
            perm, _ = Permission.objects.get_or_create(
                codename=codename,
                defaults={
                    'name': name,
                    'description': desc
                }
            )
            db_perms[codename] = perm

        self.stdout.write(f"Permisos granulares ({len(db_perms)}) registrados.")

        # 4. Create Roles
        role_owner, _ = Role.objects.get_or_create(
            company=company,
            name="Propietario Administrador",
        )
        # Owner gets all permissions
        role_owner.permissions.set(db_perms.values())

        role_manager, _ = Role.objects.get_or_create(
            company=company,
            name="Administrador de Local",
        )
        role_manager.permissions.set([
            db_perms['create_product'],
            db_perms['edit_product'],
            db_perms['open_cash_register'],
            db_perms['close_cash_register'],
            db_perms['manage_purchases'],
            db_perms['view_reports'],
            db_perms['use_pos'],
            db_perms['view_sales'],
            db_perms['view_products'],
            db_perms['manage_customers'],
            db_perms['manage_stock'],
            db_perms['manage_categories']
        ])

        role_cashier, _ = Role.objects.get_or_create(
            company=company,
            name="Cajero",
        )
        role_cashier.permissions.set([
            db_perms['open_cash_register'],
            db_perms['close_cash_register']
        ])

        self.stdout.write("Roles de sistema (Propietario, Local Manager, Cajero) configurados.")

        # 5. Create default Admin User
        admin_username = "admin"
        admin_email = "admin@velocepos.com"
        admin_pass = "admin123"

        admin_user = User.objects.filter(username=admin_username).first()
        if not admin_user:
            admin_user = User.objects.create_superuser(
                username=admin_username,
                email=admin_email,
                password=admin_pass,
                first_name="Vanessa",
                last_name="Owner",
                branch=branch_norte,
                role=role_owner
            )
            self.stdout.write(f"Superusuario administrativo creado con éxito:")
            self.stdout.write(f"  Usuario: {admin_username}")
            self.stdout.write(f"  Contraseña: {admin_pass}")
            self.stdout.write(f"  Sucursal Asignada: {branch_norte.name}")
        else:
            admin_user.branch = branch_norte
            admin_user.role = role_owner
            admin_user.save()
            self.stdout.write("Superusuario existente actualizado con sucursal y rol de propietario.")

        # 6. Create default CashRegister
        register, _ = CashRegister.objects.get_or_create(
            branch=branch_norte,
            name="Caja Principal Norte",
            defaults={'is_active': True}
        )
        CashRegister.objects.get_or_create(
            branch=branch_sur,
            name="Caja Principal Sur",
            defaults={'is_active': True}
        )
        self.stdout.write("Cajas registradoras de sucursales creadas.")

        # 7. Create general Customer
        customer, _ = Customer.objects.get_or_create(
            company=company,
            tax_id="22222222",
            defaults={
                'name': "Cliente General",
                'phone': "000-000-0000",
                'email': "general@velocepos.com",
                'address': "Ventas de mostrador"
            }
        )
        self.stdout.write("Cliente general registrado para compras rápidas de mostrador.")

        # 8. Create default Supplier
        supplier, _ = Supplier.objects.get_or_create(
            company=company,
            tax_id="901.999.888-1",
            defaults={
                'name': "Distribuidora Mayorista Andina S.A.S.",
                'phone': "+57 (601) 444-0122",
                'email': "ventas@mayoristaandino.com",
                'address': "Zona Industrial Álamos, Bogotá"
            }
        )
        self.stdout.write("Proveedor mayorista registrado.")

        # 9. Create Mock Catalog Products
        category_foods, _ = Category.objects.get_or_create(
            company=company,
            name="Alimentos",
            defaults={'description': "Productos de consumo alimentario."}
        )
        category_drinks, _ = Category.objects.get_or_create(
            company=company,
            name="Bebidas",
            defaults={'description': "Refrescos, jugos y aguas."}
        )

        p1, _ = Product.objects.get_or_create(
            company=company,
            code="ALM-001",
            defaults={
                'name': "Arroz Premium Integral 1kg",
                'barcode': "7701234567890",
                'category': category_foods,
                'brand': "Diana",
                'purchase_price': 3200.00,
                'sale_price': 4500.00,
                'is_active': True
            }
        )

        p2, _ = Product.objects.get_or_create(
            company=company,
            code="BEB-001",
            defaults={
                'name': "Gaseosa Cola Original 1.5L",
                'barcode': "7709876543210",
                'category': category_drinks,
                'brand': "Coca-Cola",
                'purchase_price': 3800.00,
                'sale_price': 5200.00,
                'is_active': True
            }
        )

        # Initialize stocks for the created products in all branches
        for p in [p1, p2]:
            for b in [branch_norte, branch_sur]:
                stock, created = InventoryStock.objects.get_or_create(
                    branch=b,
                    product=p,
                    defaults={
                        'stock': 25,
                        'min_stock': 5
                    }
                )
                if created:
                    # Write StockMovement for initial seeding
                    StockMovement.objects.create(
                        branch=b,
                        product=p,
                        movement_type='ADJUSTMENT_ADD',
                        quantity=25,
                        reason="Carga de inventario semilla",
                        user=admin_user
                    )
        
        self.stdout.write("Productos de prueba creados e inventario semilla de 25 unidades asignado a cada sucursal.")
        self.stdout.write("---")
        self.stdout.write("¡Siembra de datos finalizada con éxito!")

from django.core.management.base import BaseCommand
from django.contrib.auth import get_user_model
from django.utils import timezone
from datetime import timedelta
from accounts.models import Company, Branch, Permission, Role
from cash.models import CashRegister
from sales.models import Customer
from purchases.models import Supplier
from inventory.models import Category, Product, InventoryStock

User = get_user_model()


class Command(BaseCommand):
    help = "Crea una empresa demo con datos de ejemplo, sucursal, roles, productos y usuario admin."

    def add_arguments(self, parser):
        parser.add_argument('--client', type=str, required=True, help='Nombre del cliente o empresa demo')
        parser.add_argument('--days', type=int, default=15, help='Días de duración de la demo (default: 15)')
        parser.add_argument('--username', type=str, help='Username del usuario admin (default: demo_<client_slug>)')
        parser.add_argument('--password', type=str, default='demo1234', help='Contraseña del usuario admin (default: demo1234)')
        parser.add_argument('--tax-id', type=str, help='NIT/RUT de la empresa demo')

    def handle(self, *args, **options):
        client_name = options['client']
        days = options['days']
        password = options['password']
        tax_id = options['tax_id'] or f"900.{timezone.now().strftime('%H%M%S')}.000-1"

        slug = client_name.lower().replace(' ', '_').replace('.', '')[:20]
        username = options['username'] or f"demo_{slug}"

        self.stdout.write(f"Creando demo para: {client_name} ({days} días)...")

        # 1. Company
        company, created = Company.objects.get_or_create(
            tax_id=tax_id,
            defaults={
                'name': client_name,
                'is_demo': True,
                'demo_expires_at': timezone.now() + timedelta(days=days),
            }
        )
        if not created:
            company.is_demo = True
            company.demo_expires_at = timezone.now() + timedelta(days=days)
            company.save()
            self.stdout.write(f"Empresa existente actualizada como demo: {company.name}")
        else:
            self.stdout.write(f"Empresa demo creada: {company.name}")

        # 2. Branch
        branch, _ = Branch.objects.get_or_create(
            company=company,
            name="Sucursal Principal",
            defaults={'phone': company.phone, 'address': company.address}
        )

        # 3. Permissions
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

        # 4. Roles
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

        # 5. Cash Register
        CashRegister.objects.get_or_create(branch=branch, name="Caja Principal", defaults={'is_active': True})

        # 6. Customer
        Customer.objects.get_or_create(
            company=company, tax_id="22222222",
            defaults={'name': "Cliente General", 'phone': "000-000-0000", 'email': "general@demo.com", 'address': "Ventas de mostrador"}
        )

        # 7. Supplier
        Supplier.objects.get_or_create(
            company=company, tax_id="901.999.888-1",
            defaults={'name': "Distribuidora Demo S.A.S.", 'phone': "+57 (601) 444-0122", 'email': "ventas@demo.com", 'address': "Zona Industrial"}
        )

        # 8. Categories
        cat_foods, _ = Category.objects.get_or_create(company=company, name="Alimentos", defaults={'description': "Productos de consumo alimentario."})
        cat_drinks, _ = Category.objects.get_or_create(company=company, name="Bebidas", defaults={'description': "Refrescos, jugos y aguas."})
        cat_clean, _ = Category.objects.get_or_create(company=company, name="Limpieza", defaults={'description': "Productos de aseo y limpieza."})

        # 9. Products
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

        # 10. Admin User
        if not User.objects.filter(username=username).exists():
            admin_user = User.objects.create_superuser(
                username=username,
                email=f"{username}@demo.com",
                password=password,
                first_name=client_name.split()[0] if client_name.split() else client_name,
                last_name="Demo",
                branch=branch,
                role=role_owner,
                is_demo=True
            )
            self.stdout.write(self.style.SUCCESS(f"Usuario admin creado: {username} / {password}"))
        else:
            self.stdout.write(f"Usuario '{username}' ya existe. Saltando creación.")

        self.stdout.write(self.style.SUCCESS(f"--- Demo '{client_name}' lista ---"))
        self.stdout.write(f"  Empresa: {company.name} (expira: {company.demo_expires_at.strftime('%d/%m/%Y')})")
        self.stdout.write(f"  Sucursal: {branch.name}")
        self.stdout.write(f"  Usuario: {username}")
        self.stdout.write(f"  Contraseña: {password}")

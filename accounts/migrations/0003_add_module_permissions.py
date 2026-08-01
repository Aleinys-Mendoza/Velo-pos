from django.db import migrations

NEW_PERMISSIONS = [
    ('use_pos', 'Usar Punto de Venta', 'Permite acceder al módulo de Punto de Venta (vender y emitir ticket).'),
    ('view_sales', 'Ver Historial de Ventas', 'Permite consultar el historial de ventas.'),
    ('manage_customers', 'Administrar Clientes', 'Permite registrar y gestionar clientes.'),
    ('view_products', 'Ver Productos', 'Permite consultar el catálogo de productos.'),
    ('manage_stock', 'Ajustar Stock', 'Permite realizar ajustes de inventario.'),
    ('manage_categories', 'Administrar Categorías', 'Permite gestionar categorías de productos.'),
]

OWNER_KEYWORDS = ('propietario', 'administrador', 'owner', 'gerente', 'manager')


def create_permissions(apps, schema_editor):
    Permission = apps.get_model('accounts', 'Permission')
    Role = apps.get_model('accounts', 'Role')
    db_alias = schema_editor.connection.alias

    perm_map = {}
    for codename, name, desc in NEW_PERMISSIONS:
        perm, _ = Permission.objects.using(db_alias).get_or_create(
            codename=codename,
            defaults={'name': name, 'description': desc}
        )
        perm_map[codename] = perm

    # Los roles tipo propietario/administrador reciben todos los permisos nuevos
    # para no romper su acceso actual a los módulos del sistema.
    for role in Role.objects.using(db_alias).all():
        lower = role.name.lower()
        if any(k in lower for k in OWNER_KEYWORDS):
            role.permissions.add(*perm_map.values())


def remove_permissions(apps, schema_editor):
    Permission = apps.get_model('accounts', 'Permission')
    for codename, _, _ in NEW_PERMISSIONS:
        Permission.objects.filter(codename=codename).delete()


class Migration(migrations.Migration):

    dependencies = [
        ('accounts', '0002_company_demo_expires_at_company_is_demo_and_more'),
    ]

    operations = [
        migrations.RunPython(create_permissions, remove_permissions),
    ]

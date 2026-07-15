from django.core.management.base import BaseCommand
from django.contrib.auth import get_user_model

User = get_user_model()


class Command(BaseCommand):
    help = "Crea un superusuario si no existe ninguno."

    def add_arguments(self, parser):
        parser.add_argument('--username', type=str, default='admin', help='Username del superusuario')
        parser.add_argument('--email', type=str, default='admin@velospos.com', help='Email del superusuario')
        parser.add_argument('--password', type=str, default='admin123', help='Contraseña del superusuario')

    def handle(self, *args, **options):
        if User.objects.filter(is_superuser=True).exists():
            self.stdout.write("Ya existe un superusuario. Saltando.")
            return

        username = options['username']
        email = options['email']
        password = options['password']

        if not User.objects.filter(username=username).exists():
            User.objects.create_superuser(
                username=username,
                email=email,
                password=password
            )
            self.stdout.write(self.style.SUCCESS(f"Superusuario '{username}' creado exitosamente."))
        else:
            self.stdout.write(f"El usuario '{username}' ya existe pero no es superusuario.")

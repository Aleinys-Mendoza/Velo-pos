import os
from django.core.management.base import BaseCommand
from django.contrib.auth import get_user_model

User = get_user_model()


class Command(BaseCommand):
    help = "Crea o actualiza un superusuario usando variables de entorno."

    def add_arguments(self, parser):
        parser.add_argument('--username', type=str, default=os.environ.get('DJANGO_SUPERUSER_USERNAME', 'admin'))
        parser.add_argument('--email', type=str, default=os.environ.get('DJANGO_SUPERUSER_EMAIL', 'admin@ednytatto.com'))
        parser.add_argument('--password', type=str, default=os.environ.get('DJANGO_SUPERUSER_PASSWORD', 'admin123'))

    def handle(self, *args, **options):
        username = options['username']
        email = options['email']
        password = options['password']

        user = User.objects.filter(username=username).first()
        if user is None:
            User.objects.create_superuser(
                username=username,
                email=email,
                password=password
            )
            self.stdout.write(self.style.SUCCESS(f"Superusuario '{username}' creado exitosamente."))
        else:
            if password:
                user.set_password(password)
            user.email = email
            user.is_superuser = True
            user.is_staff = True
            user.save()
            self.stdout.write(self.style.SUCCESS(f"Superusuario '{username}' actualizado exitosamente."))

from functools import wraps
from django.shortcuts import redirect
from django.contrib import messages
from accounts.models import UserActivityLog


def log_activity(user, action, request=None):
    """
    Utility function to log user activity inside the POS system.
    """
    ip_address = None
    if request:
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            ip_address = x_forwarded_for.split(',')[0].strip()
        else:
            ip_address = request.META.get('REMOTE_ADDR')

    UserActivityLog.objects.create(
        user=user,
        action=action,
        ip_address=ip_address
    )


def demo_expiration_required(view_func):
    """
    Decorador que bloquea acciones de escritura si la empresa demo ha expirado.
    Las empresas no-demo y los superusuarios pasan sin restricción.
    """
    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        user = request.user
        company = getattr(user, 'company', None)

        if company and company.is_demo and company.is_expired:
            messages.error(
                request,
                "La demo ha expirado. Contacte al proveedor para continuar usando el sistema."
            )
            return redirect('dashboard')

        return view_func(request, *args, **kwargs)

    return _wrapped

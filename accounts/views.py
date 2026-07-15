from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from django.contrib.auth import update_session_auth_hash
from django.contrib import messages
from accounts.utils import log_activity

#Vistas del usuario para cambiar contraseñas
@login_required
def profile(request):
    user = request.user

    if request.method == 'POST':
        action = request.POST.get('action')

        if action == 'update_profile':
            first_name = request.POST.get('first_name', '').strip()
            last_name = request.POST.get('last_name', '').strip()
            phone = request.POST.get('phone', '').strip()
            email = request.POST.get('email', '').strip()

            user.first_name = first_name
            user.last_name = last_name
            user.phone = phone
            user.email = email
            user.save()

            log_activity(user, "Actualizó su perfil de usuario", request)
            messages.success(request, "Perfil actualizado correctamente.")
            return redirect('profile')

        elif action == 'change_password':
            current_password = request.POST.get('current_password')
            new_password1 = request.POST.get('new_password1')
            new_password2 = request.POST.get('new_password2')

            if not user.check_password(current_password):
                messages.error(request, "La contraseña actual es incorrecta.")
                return redirect('profile')

            if new_password1 != new_password2:
                messages.error(request, "Las contraseñas nuevas no coinciden.")
                return redirect('profile')

            if len(new_password1) < 8:
                messages.error(request, "La contraseña debe tener al menos 8 caracteres.")
                return redirect('profile')

            user.set_password(new_password1)
            user.save()
            update_session_auth_hash(request, user)  #actualiza la sesión para que el usuario no se cierre sesión después de cambiar la contraseña

            log_activity(user, "Cambió su contraseña de acceso", request)
            messages.success(request, "Contraseña cambiada exitosamente.")
            return redirect('profile')

    from accounts.models import UserActivityLog
    recent_activity = UserActivityLog.objects.filter(user=user).order_by('-timestamp')[:10]

    context = {
        'recent_activity': recent_activity,
    }
    return render(request, 'accounts/profile.html', context)

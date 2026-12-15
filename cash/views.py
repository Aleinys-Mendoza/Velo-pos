from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.utils import timezone
from django.db.models import Sum
from decimal import Decimal
from cash.models import CashRegister, CashSession, CashMovement
from sales.models import Payment
from accounts.models import Branch
from accounts.utils import log_activity, demo_expiration_required, permission_required

@login_required
@permission_required(['open_cash_register', 'close_cash_register'])
def cash_control(request):
    user = request.user
    branch = user.branch

    if not branch:
        if user.company:
            branch = Branch.objects.filter(company=user.company).first()
        else:
            branch = Branch.objects.first()

    if not branch:
        messages.error(request, "No hay sucursales registradas en el sistema.")
        return redirect('dashboard')

    # Fetch active session (propia o de la sucursal)
    active_session = CashSession.objects.filter(
        cash_register__branch=branch,
        user=user,
        status='OPEN'
    ).first()
    branch_open_session = CashSession.objects.filter(
        cash_register__branch=branch,
        status='OPEN'
    ).select_related('user', 'cash_register').first()
    if not active_session and branch_open_session:
        active_session = branch_open_session

    # Calculations if active session exists
    expected_cash = 0.00
    sales_total_count = 0
    extra_in = 0.00
    extra_out = 0.00

    if active_session:
        # Cash sales
        sales_cash_val = Payment.objects.filter(
            sale__cash_session=active_session,
            payment_method='CASH'
        ).aggregate(total=Sum('amount'))['total'] or 0.00
        
        # Extra adjustments
        extra_in = CashMovement.objects.filter(cash_session=active_session, movement_type='IN').aggregate(total=Sum('amount'))['total'] or Decimal('0.00')
        extra_out = CashMovement.objects.filter(cash_session=active_session, movement_type='OUT').aggregate(total=Sum('amount'))['total'] or Decimal('0.00')

        expected_cash = Decimal(str(active_session.initial_amount)) + Decimal(str(sales_cash_val)) + Decimal(str(extra_in)) - Decimal(str(extra_out))
        sales_total_count = active_session.sales.count()

    # Registers list
    registers = CashRegister.objects.filter(branch=branch, is_active=True)

    # Turnos history
    recent_sessions = CashSession.objects.filter(cash_register__branch=branch).select_related('user', 'cash_register')[:10]

    context = {
        'active_session': active_session,
        'expected_cash': f"{expected_cash:,.2f}",
        'sales_total_count': sales_total_count,
        'extra_in': f"{extra_in:,.2f}",
        'extra_out': f"{extra_out:,.2f}",
        'registers': registers,
        'recent_sessions': recent_sessions
    }
    return render(request, 'cash/cash_control.html', context)

@login_required
@permission_required('open_cash_register')
@demo_expiration_required
def cash_open(request):
    if request.method == 'POST':
        user = request.user
        register_id = request.POST.get('cash_register')
        initial_amount = Decimal(str(request.POST.get('initial_amount', 0) or 0))
        if initial_amount < 0:
            messages.error(request, "El monto inicial no puede ser negativo.")
            return redirect('cash_control')

        branch = user.branch or (Branch.objects.filter(company=user.company).first() if user.company else None)
        register = get_object_or_404(CashRegister, id=register_id, branch=branch)

        # Check existing open
        existing = CashSession.objects.filter(cash_register=register, user=user, status='OPEN').first()
        if existing:
            messages.warning(request, "Ya tiene un turno abierto en esta caja.")
            return redirect('cash_control')

        session = CashSession.objects.create(
            cash_register=register,
            user=user,
            initial_amount=initial_amount,
            expected_amount=initial_amount,
            status='OPEN'
        )

        log_activity(user, f"Abrió la caja '{register.name}' con base de ${initial_amount:,.0f}", request)
        messages.success(request, f"Caja '{register.name}' abierta con éxito.")
        
    return redirect('cash_control')

@login_required
@permission_required('close_cash_register')
@demo_expiration_required
def cash_close(request, session_id):
    if request.method == 'POST':
        user = request.user
        session = get_object_or_404(CashSession, id=session_id, user=user, status='OPEN')

        counted_amount = Decimal(str(request.POST.get('counted_amount', 0) or 0))

        sales_cash_val = Payment.objects.filter(
            sale__cash_session=session,
            payment_method='CASH'
        ).aggregate(total=Sum('amount'))['total'] or Decimal('0.00')
        extra_in = CashMovement.objects.filter(cash_session=session, movement_type='IN').aggregate(total=Sum('amount'))['total'] or Decimal('0.00')
        extra_out = CashMovement.objects.filter(cash_session=session, movement_type='OUT').aggregate(total=Sum('amount'))['total'] or Decimal('0.00')

        expected_cash = Decimal(str(session.initial_amount)) + Decimal(str(sales_cash_val)) + Decimal(str(extra_in)) - Decimal(str(extra_out))

        session.expected_amount = expected_cash
        session.counted_amount = counted_amount
        session.difference = counted_amount - expected_cash
        session.status = 'CLOSED'
        session.closed_at = timezone.now()
        session.save()

        log_activity(user, f"Cerró la caja '{session.cash_register.name}'. Diferencia: ${session.difference:,.0f}", request)
        
        if session.difference < 0:
            messages.warning(request, f"Turno cerrado con un faltante de: ${abs(session.difference):,.0f}")
        elif session.difference > 0:
            messages.success(request, f"Turno cerrado con un sobrante de: ${session.difference:,.0f}")
        else:
            messages.success(request, "Turno cerrado con arqueo perfecto.")

    return redirect('cash_control')

@login_required
@permission_required(['open_cash_register', 'close_cash_register'])
@demo_expiration_required
def cash_movement(request, session_id):
    if request.method == 'POST':
        user = request.user
        session = get_object_or_404(CashSession, id=session_id, user=user, status='OPEN')

        movement_type = request.POST.get('movement_type')
        try:
            amount = Decimal(str(request.POST.get('amount', 0) or 0))
        except Exception:
            amount = Decimal('0')
        reason = (request.POST.get('reason') or '').strip()

        if movement_type not in ('IN', 'OUT') or amount <= 0:
            messages.error(request, "Movimiento inválido.")
            return redirect('cash_control')

        CashMovement.objects.create(
            cash_session=session,
            movement_type=movement_type,
            amount=amount,
            reason=reason,
            user=user
        )

        log_activity(user, f"Registró movimiento extra en caja ({movement_type}) por ${amount:,.0f}: {reason}", request)
        messages.success(request, "Movimiento registrado correctamente.")

    return redirect('cash_control')

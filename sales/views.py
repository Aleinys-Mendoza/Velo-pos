from decimal import Decimal
import json
from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.db import transaction
from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Q
from django.utils import timezone
from datetime import datetime, timedelta
from accounts.models import Branch, Company
from inventory.models import Product, Category, InventoryStock, StockMovement
from cash.models import CashSession
from sales.models import Customer, Sale, SaleDetail, Payment
from accounts.utils import log_activity, demo_expiration_required, permission_required


@login_required
@permission_required('use_pos')
def pos(request):
    user = request.user
    branch = user.branch
    company = user.company

    if not branch:
        if company:
            branch = Branch.objects.filter(company=company).first()
        else:
            branch = Branch.objects.first()

    if not branch:
        messages.error(request, "No hay sucursales registradas en el sistema. Cree una sucursal primero.")
        return redirect('dashboard')

    # Fetch stocks for the user's branch
    stocks = InventoryStock.objects.filter(branch=branch, product__is_active=True).select_related('product')

    products_list = []
    for s in stocks:
        products_list.append({
            'id': s.product.id,
            'name': s.product.name,
            'code': s.product.code,
            'barcode': s.product.barcode,
            'purchase_price': float(s.product.purchase_price),
            'sale_price': float(s.product.sale_price),
            'image_url': s.product.image.url if s.product.image else None,
            'category_id': s.product.category_id,
            'stock': s.stock,
            'min_stock': s.min_stock,
            'is_active': s.product.is_active,
        })

    # Find if there is an active cash session for this user/branch
    active_session = CashSession.objects.filter(
        cash_register__branch=branch,
        user=user,
        status='OPEN'
    ).first()

    categories = Category.objects.filter(company=branch.company, is_active=True)
    customers = Customer.objects.filter(company=branch.company, is_active=True)

    context = {
        'products_json': json.dumps(products_list),
        'categories': categories,
        'customers': customers,
        'active_session': active_session,
    }
    return render(request, 'sales/pos.html', context)


@login_required
@permission_required('use_pos')
@demo_expiration_required
@transaction.atomic
def checkout(request):
    if request.method != 'POST':
        return JsonResponse({'success': False, 'error': 'Método no permitido.'}, status=405)

    user = request.user
    branch = user.branch
    if not branch:
        if user.company:
            branch = Branch.objects.filter(company=user.company).first()
        else:
            branch = Branch.objects.first()

    # Verify active cash session
    active_session = CashSession.objects.filter(
        cash_register__branch=branch,
        user=user,
        status='OPEN'
    ).first()

    if not active_session:
        return JsonResponse({'success': False, 'error': 'No hay un turno de caja abierto para registrar la venta.'}, status=400)

    try:
        data = json.loads(request.body)

        customer_id = data.get('customer_id')
        subtotal = Decimal(str(data.get('subtotal', 0)))
        discount = Decimal(str(data.get('discount', 0)))
        tax_rate = Decimal(str(data.get('tax_rate', 19.00)))
        tax_amount = Decimal(str(data.get('tax_amount', 0)))
        total = Decimal(str(data.get('total', 0)))
        payment_method = data.get('payment_method', 'CASH')
        amount_paid = Decimal(str(data.get('amount_paid', 0)))
        reference = data.get('reference', '')
        items = data.get('items', [])

        if not items:
            return JsonResponse({'success': False, 'error': 'El carrito de ventas está vacío.'}, status=400)

        # Get customer (optional; sale can be registered without one)
        customer = None
        if customer_id:
            customer = Customer.objects.filter(id=customer_id, company=branch.company).first()

        # Create Sale
        sale = Sale.objects.create(
            branch=branch,
            customer=customer,
            user=user,
            cash_session=active_session,
            subtotal=subtotal,
            discount=discount,
            tax_rate=tax_rate,
            tax_amount=tax_amount,
            total=total,
            payment_status='PAID'
        )

        # Create Payment
        Payment.objects.create(
            sale=sale,
            payment_method=payment_method,
            amount=total,
            reference=reference
        )

        # Process each detail item and decrease stock
        for item in items:
            product_id = item.get('id')
            qty = int(item.get('qty', 1))
            price = float(item.get('price', 0))
            cost = float(item.get('cost', 0))

            product = get_object_or_404(Product, id=product_id, company=branch.company)

            # Fetch inventory stock
            inv_stock = get_object_or_404(InventoryStock, branch=branch, product=product)

            if inv_stock.stock < qty:
                raise ValueError(f"Stock insuficiente para el producto {product.name}. Disponible: {inv_stock.stock}")

            # Decrement stock
            inv_stock.stock -= qty
            inv_stock.save()

            # Record stock movement
            StockMovement.objects.create(
                branch=branch,
                product=product,
                movement_type='OUTPUT_SALE',
                quantity=qty,
                reason=f"Venta #{sale.id}",
                user=user
            )

            # Create sale detail
            SaleDetail.objects.create(
                sale=sale,
                product=product,
                quantity=qty,
                price=price,
                cost=cost,
                subtotal=price * qty
            )

        # If paying in cash, increment expected register balance
        if payment_method == 'CASH':
            active_session.expected_amount = active_session.expected_amount + sale.total
            active_session.save()

        # Update customer loyalty points (1 point per $1000 sold)
        if customer:
            customer.points += int(sale.total // 1000)
            customer.save()

        log_activity(user, f"Registró la venta #{sale.id} por un total de ${sale.total:.0f}", request)

        return JsonResponse({'success': True, 'sale_id': sale.id})

    except ValueError as val_err:
        transaction.set_rollback(True)
        return JsonResponse({'success': False, 'error': str(val_err)}, status=400)
    
    except Exception as e:
        transaction.set_rollback(True)
        return JsonResponse({'success': False,'error': str(e)}, status=500)
        
        
    


@login_required
@permission_required(['use_pos', 'view_sales'])
def invoice(request, sale_id):
    user = request.user
    company = user.company

    # Secure: Ensure query restricts to user's company
    sale = get_object_or_404(Sale, id=sale_id, branch__company=company)

    return render(request, 'sales/invoice.html', {'sale': sale})


@login_required
@permission_required('manage_customers')
def customer_list(request):
    user = request.user
    company = user.company
    if not company:
        messages.error(request, "El usuario no tiene una empresa asignada.")
        return redirect('dashboard')

    customers = Customer.objects.filter(company=company)

    if request.method == 'POST':
        name = request.POST.get('name')
        tax_id = request.POST.get('tax_id', '')
        phone = request.POST.get('phone', '')
        email = request.POST.get('email', '')
        address = request.POST.get('address', '')

        if name:
            cust = Customer.objects.create(
                company=company,
                name=name,
                tax_id=tax_id,
                phone=phone,
                email=email,
                address=address
            )
            log_activity(user, f"Creó el cliente {cust.name}", request)
            messages.success(request, f"Cliente {cust.name} registrado correctamente.")
            return redirect('customer_list')

    context = {
        'customers': customers
    }
    return render(request, 'sales/customer_list.html', context)


@login_required
@permission_required('view_sales')
def sale_list(request):
    """Historial de ventas con filtros y paginación."""
    user = request.user
    company = user.company
    if not company:
        messages.error(request, "El usuario no tiene una empresa asignada.")
        return redirect('dashboard')

    # Date filters
    today = timezone.localdate()
    start_date_str = request.GET.get('start_date', (today - timedelta(days=30)).strftime('%Y-%m-%d'))
    end_date_str = request.GET.get('end_date', today.strftime('%Y-%m-%d'))
    search_q = request.GET.get('q', '')
    payment_filter = request.GET.get('payment_method', '')
    branch_filter = request.GET.get('branch', '')

    try:
        start_dt = timezone.make_aware(datetime.strptime(start_date_str, '%Y-%m-%d'))
        end_dt = timezone.make_aware(datetime.combine(datetime.strptime(end_date_str, '%Y-%m-%d'), datetime.max.time()))
    except ValueError:
        start_dt = timezone.make_aware(datetime.combine(today - timedelta(days=30), datetime.min.time()))
        end_dt = timezone.make_aware(datetime.combine(today, datetime.max.time()))

    sales = Sale.objects.filter(
        branch__company=company,
        created_at__range=(start_dt, end_dt)
    ).select_related('customer', 'user', 'branch', 'cash_session').prefetch_related('payments')

    # Branch restriction for non-admin users
    if user.branch:
        sales = sales.filter(branch=user.branch)
    elif branch_filter:
        sales = sales.filter(branch_id=branch_filter)

    # Search filter
    if search_q:
        sales = sales.filter(
            Q(customer__name__icontains=search_q) |
            Q(user__username__icontains=search_q) |
            Q(id__icontains=search_q)
        )

    # Payment method filter
    if payment_filter:
        sales = sales.filter(payments__payment_method=payment_filter)

    sales = sales.order_by('-created_at')

    # Pagination
    paginator = Paginator(sales, 25)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    # Statistics for filtered period
    from django.db.models import Sum, Count
    stats = sales.aggregate(
        total_revenue=Sum('total'),
        total_sales=Count('id')
    )

    branches = Branch.objects.filter(company=company)
    payment_method_choices = Payment.PAYMENT_METHODS

    context = {
        'page_obj': page_obj,
        'start_date': start_date_str,
        'end_date': end_date_str,
        'search_q': search_q,
        'payment_filter': payment_filter,
        'branch_filter': branch_filter,
        'branches': branches,
        'payment_method_choices': payment_method_choices,
        'total_revenue': stats['total_revenue'] or 0,
        'total_sales': stats['total_sales'] or 0,
    }
    return render(request, 'sales/sale_list.html', context)


@login_required
@permission_required('view_sales')
def sale_detail(request, sale_id):
    """Vista detallada de una venta específica."""
    user = request.user
    company = user.company
    sale = get_object_or_404(Sale, id=sale_id, branch__company=company)
    return render(request, 'sales/sale_detail.html', {'sale': sale})

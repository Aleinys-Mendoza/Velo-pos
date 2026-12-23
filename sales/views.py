from decimal import Decimal, ROUND_HALF_UP
import json
import logging
import threading
import urllib.error
import urllib.request
from django.conf import settings
from django.core.mail import EmailMessage
from django.core.validators import validate_email
from django.template.loader import render_to_string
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

logger = logging.getLogger(__name__)


def send_invoice_via_resend(to_email, subject, html_body):
    payload = {
        'from': settings.RESEND_FROM_EMAIL,
        'to': [to_email],
        'subject': subject,
        'html': html_body,
    }
    request = urllib.request.Request(
        'https://api.resend.com/emails',
        data=json.dumps(payload).encode('utf-8'),
        headers={
            'Authorization': f'Bearer {settings.RESEND_API_KEY}',
            'Content-Type': 'application/json',
            'User-Agent': 'EdnyTatto-POS/1.0',
        },
        method='POST',
    )
    try:
        with urllib.request.urlopen(request, timeout=settings.EMAIL_TIMEOUT) as response:
            result = response.read().decode(errors='replace')
        logger.info('Factura enviada por Resend a %s: %s', to_email, result[:200])
    except urllib.error.HTTPError as err:
        detail = err.read().decode(errors='replace')[:300]
        raise RuntimeError(f'Resend HTTP {err.code}: {detail}') from err


def _money(value):
    return value.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)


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

    # Find if there is an active cash session for this user/branch (o abierta en la sucursal)
    active_session = CashSession.objects.filter(
        cash_register__branch=branch,
        user=user,
        status='OPEN'
    ).first()
    if not active_session:
        active_session = CashSession.objects.filter(
            cash_register__branch=branch,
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
    active_session = CashSession.objects.select_for_update().filter(
        cash_register__branch=branch,
        user=user,
        status='OPEN'
    ).first()
    if not active_session:
        active_session = CashSession.objects.select_for_update().filter(
            cash_register__branch=branch,
            status='OPEN'
        ).first()

    if not active_session:
        return JsonResponse({'success': False, 'error': 'No hay un turno de caja abierto para registrar la venta.'}, status=400)

    try:
        data = json.loads(request.body)

        customer_id = data.get('customer_id')
        global_discount = Decimal(str(data.get('discount', 0) or 0))
        tax_rate = Decimal(str(data.get('tax_rate', 0) or 0))
        payment_method = data.get('payment_method', 'CASH')
        amount_paid = Decimal(str(data.get('amount_paid', 0) or 0))
        reference = (data.get('reference') or '').strip()
        invoice_email = (data.get('invoice_email') or '').strip()
        items = data.get('items', [])

        if not items:
            return JsonResponse({'success': False, 'error': 'El carrito de ventas está vacío.'}, status=400)
        if payment_method not in dict(Payment.PAYMENT_METHODS):
            return JsonResponse({'success': False, 'error': 'Método de pago inválido.'}, status=400)
        if global_discount < 0:
            return JsonResponse({'success': False, 'error': 'El descuento no puede ser negativo.'}, status=400)
        if tax_rate < 0:
            return JsonResponse({'success': False, 'error': 'La tasa de impuesto es inválida.'}, status=400)

        customer = None
        if customer_id:
            customer = Customer.objects.filter(id=customer_id, company=branch.company, is_active=True).first()
            if not customer:
                return JsonResponse({'success': False, 'error': 'Cliente inválido.'}, status=400)

        if not invoice_email and customer and customer.email:
            invoice_email = customer.email.strip()
        if invoice_email:
            try:
                validate_email(invoice_email)
            except Exception:
                return JsonResponse({'success': False, 'error': 'El correo electrónico para la factura no es válido.'}, status=400)

        # Agrupar items por producto y validar
        qty_by_product = {}
        discount_by_product = {}
        for item in items:
            try:
                product_id = int(item.get('id'))
                qty = int(item.get('qty', 0))
                line_discount = Decimal(str(item.get('discount', 0) or 0))
            except (TypeError, ValueError):
                return JsonResponse({'success': False, 'error': 'Item de carrito inválido.'}, status=400)
            if qty <= 0:
                return JsonResponse({'success': False, 'error': 'La cantidad debe ser mayor a cero.'}, status=400)
            if line_discount < 0:
                return JsonResponse({'success': False, 'error': 'El descuento por producto no puede ser negativo.'}, status=400)
            qty_by_product[product_id] = qty_by_product.get(product_id, 0) + qty
            discount_by_product[product_id] = _money(discount_by_product.get(product_id, Decimal('0.00')) + line_discount)

        product_ids = list(qty_by_product.keys())
        products = {p.id: p for p in Product.objects.filter(id__in=product_ids, company=branch.company, is_active=True)}
        if len(products) != len(product_ids):
            return JsonResponse({'success': False, 'error': 'Uno o más productos no son válidos para esta sucursal/empresa.'}, status=400)

        stocks = {
            s.product_id: s
            for s in InventoryStock.objects.select_for_update().filter(branch=branch, product_id__in=product_ids)
        }

        # Calcular totales desde BD (no confiar en montos del cliente)
        lines = []
        gross_subtotal = Decimal('0.00')
        for product_id, qty in qty_by_product.items():
            product = products[product_id]
            inv_stock = stocks.get(product_id)
            if not inv_stock:
                raise ValueError(f"El producto {product.name} no tiene inventario configurado en esta sucursal.")
            if inv_stock.stock < qty:
                raise ValueError(f"Stock insuficiente para el producto {product.name}. Disponible: {inv_stock.stock}")

            line_base = Decimal(str(product.sale_price)) * qty
            line_discount = _money(discount_by_product.get(product_id, Decimal('0.00')))
            if line_discount > line_base:
                return JsonResponse({'success': False, 'error': f'El descuento de {product.name} no puede ser mayor al valor de la línea.'}, status=400)
            line_subtotal = _money(line_base - line_discount)
            gross_subtotal += line_subtotal
            lines.append({
                'product': product,
                'stock': inv_stock,
                'qty': qty,
                'price': _money(Decimal(str(product.sale_price))),
                'cost': _money(Decimal(str(product.purchase_price))),
                'discount': line_discount,
                'subtotal': line_subtotal,
            })

        gross_subtotal = _money(gross_subtotal)
        if global_discount > gross_subtotal:
            return JsonResponse({'success': False, 'error': 'El descuento global no puede ser mayor al subtotal.'}, status=400)

        net_total = _money(gross_subtotal - global_discount)
        if tax_rate > 0:
            subtotal_base = _money(net_total / (Decimal('1') + (tax_rate / Decimal('100'))))
            tax_amount = _money(net_total - subtotal_base)
        else:
            subtotal_base = net_total
            tax_amount = _money(Decimal('0.00'))
        total = net_total

        if payment_method == 'CASH' and amount_paid < total:
            return JsonResponse({'success': False, 'error': 'El monto recibido en efectivo es insuficiente.'}, status=400)

        if payment_method != 'CASH':
            amount_paid = total

        sale = Sale.objects.create(
            branch=branch,
            customer=customer,
            user=user,
            cash_session=active_session,
            subtotal=subtotal_base,
            discount=_money(global_discount),
            tax_rate=tax_rate,
            tax_amount=tax_amount,
            total=total,
            payment_status='PAID',
            invoice_email=invoice_email
        )

        Payment.objects.create(
            sale=sale,
            payment_method=payment_method,
            amount=total,
            reference=reference
        )

        for line in lines:
            inv_stock = line['stock']
            product = line['product']
            qty = line['qty']

            inv_stock.stock -= qty
            inv_stock.save(update_fields=['stock'])

            StockMovement.objects.create(
                branch=branch,
                product=product,
                movement_type='OUTPUT_SALE',
                quantity=qty,
                reason=f"Venta #{sale.id}",
                user=user
            )

            SaleDetail.objects.create(
                sale=sale,
                product=product,
                quantity=qty,
                price=line['price'],
                cost=line['cost'],
                discount=line['discount'],
                subtotal=line['subtotal']
            )

        if payment_method == 'CASH':
            session_locked = CashSession.objects.select_for_update().get(id=active_session.id)
            session_locked.expected_amount = (Decimal(str(session_locked.expected_amount)) + total)
            session_locked.save(update_fields=['expected_amount'])

        if customer:
            customer.points += int(total // 1000)
            customer.save(update_fields=['points'])

        log_activity(user, f"Registró la venta #{sale.id} por un total de ${sale.total:.0f}", request)

        if invoice_email:
            sale_id = sale.id
            html_body = render_to_string('sales/invoice_email.html', {'sale': sale})

            def send_invoice_async():
                subject = f'Factura #{sale_id} - EdnyTatto'
                try:
                    if settings.RESEND_API_KEY:
                        send_invoice_via_resend(invoice_email, subject, html_body)
                    else:
                        if not settings.EMAIL_HOST:
                            logger.warning(
                                'No hay proveedor de correo configurado (RESEND_API_KEY o EMAIL_HOST vacíos): '
                                'la factura #%s solo se imprimió en logs y NO se envió.', sale_id
                            )
                        mail = EmailMessage(
                            subject=subject,
                            body=html_body,
                            from_email=settings.DEFAULT_FROM_EMAIL,
                            to=[invoice_email],
                        )
                        mail.content_subtype = 'html'
                        mail.send(fail_silently=False)
                except Exception as mail_err:
                    logger.warning('No se pudo enviar factura de venta #%s a %s: %s', sale_id, invoice_email, mail_err)

            transaction.on_commit(lambda: threading.Thread(target=send_invoice_async, daemon=True).start())

        return JsonResponse({
            'success': True,
            'sale_id': sale.id,
            'invoice_email': invoice_email,
        })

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
        sales = sales.filter(payments__payment_method=payment_filter).distinct()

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
    qs = Sale.objects.filter(id=sale_id, branch__company=company)
    if user.branch:
        qs = qs.filter(branch=user.branch)
    sale = get_object_or_404(qs)
    return render(request, 'sales/sale_detail.html', {'sale': sale})

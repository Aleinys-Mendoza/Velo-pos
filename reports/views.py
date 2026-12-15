from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db.models import Sum, Count, F
from django.utils import timezone
from datetime import datetime, timedelta
from sales.models import Sale, SaleDetail, Payment
from inventory.models import InventoryStock
from cash.models import CashMovement
from accounts.models import Branch
from accounts.utils import permission_required

@login_required
@permission_required('view_reports')
def reports_dashboard(request):
    user = request.user
    company = user.company

    if not company:
        messages.error(request, "El usuario no tiene una empresa asignada.")
        return redirect('dashboard')

    # Date filters
    start_date_str = request.GET.get('start_date')
    end_date_str = request.GET.get('end_date')
    branch_id = request.GET.get('branch')

    # Defaults to last 30 days
    today = timezone.localdate()
    if start_date_str:
        start_date = timezone.make_aware(datetime.strptime(start_date_str, '%Y-%m-%d'))
    else:
        start_date = timezone.make_aware(datetime.combine(today - timedelta(days=30), datetime.min.time()))

    if end_date_str:
        end_date = timezone.make_aware(datetime.strptime(end_date_str, '%Y-%m-%d'))
    else:
        end_date = timezone.make_aware(datetime.combine(today, datetime.max.time()))

    # Build queries
    sales_query = Sale.objects.filter(created_at__range=(start_date, end_date))
    stock_query = InventoryStock.objects.all()
    cash_moves_query = CashMovement.objects.filter(created_at__range=(start_date, end_date))

    # Restrict queries to user company
    sales_query = sales_query.filter(branch__company=company)
    stock_query = stock_query.filter(branch__company=company)
    cash_moves_query = cash_moves_query.filter(cash_session__cash_register__branch__company=company)

    # Restrict to branch if user has branch, or filter by requested branch
    if user.branch:
        sales_query = sales_query.filter(branch=user.branch)
        stock_query = stock_query.filter(branch=user.branch)
        cash_moves_query = cash_moves_query.filter(cash_session__cash_register__branch=user.branch)
    elif branch_id:
        sales_query = sales_query.filter(branch_id=branch_id)
        stock_query = stock_query.filter(branch_id=branch_id)
        cash_moves_query = cash_moves_query.filter(cash_session__cash_register__branch_id=branch_id)

    # 1. Total revenue (total cobrado, IVA incluido)
    total_revenue_val = sales_query.aggregate(total_sum=Sum('total'))['total_sum'] or 0
    total_revenue = f"{float(total_revenue_val):,.0f}"

    # 2. Cost and margins (ganancia = ventas sin IVA - costo)
    total_base_val = sales_query.aggregate(total_sum=Sum('subtotal'))['total_sum'] or 0
    details_query = SaleDetail.objects.filter(sale__in=sales_query)
    total_cost_val = 0.0
    for d in details_query:
        total_cost_val += float(d.quantity) * float(d.cost)
    total_cost = f"{total_cost_val:,.0f}"

    total_profit_val = float(total_base_val) - total_cost_val
    total_profit = f"{total_profit_val:,.0f}"

    # 3. Payments by method
    # Since we can have multiple payments for a sale, let's group payments linked to the filtered sales
    payment_methods_query = Payment.objects.filter(sale__in=sales_query).values('payment_method').annotate(
        count=Count('id'),
        total=Sum('amount')
    )
    
    # Map raw results to friendly format
    payment_methods = []
    method_choices = dict(Payment.PAYMENT_METHODS)
    for pm in payment_methods_query:
        payment_methods.append({
            'get_method_display': method_choices.get(pm['payment_method'], pm['payment_method']),
            'count': pm['count'],
            'total': f"{pm['total']:,.0f}"
        })

    # 4. Out of stock products
    out_of_stock = stock_query.filter(stock=0).select_related('product', 'branch')

    # 5. Recent Cash movements
    recent_cash_movements = cash_moves_query.select_related('cash_session__cash_register__branch', 'user')[:10]

    branches = Branch.objects.filter(company=company)

    context = {
        'start_date': start_date,
        'end_date': end_date,
        'current_branch': branch_id,
        'total_revenue': total_revenue,
        'total_cost': total_cost,
        'total_profit': total_profit,
        'payment_methods': payment_methods,
        'out_of_stock': out_of_stock,
        'recent_cash_movements': recent_cash_movements,
        'branches': branches
    }
    return render(request, 'reports/reports_dashboard.html', context)

import json
from decimal import Decimal

from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db.models import Sum, Count, F, DecimalField, ExpressionWrapper
from django.db.models.functions import TruncMonth
from django.utils import timezone
from datetime import datetime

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

    today = timezone.localdate()
    try:
        selected_year = int(request.GET.get('year', today.year))
    except (TypeError, ValueError):
        selected_year = today.year
    branch_id = request.GET.get('branch')

    start_date = timezone.make_aware(datetime(selected_year, 1, 1, 0, 0, 0))
    end_date = timezone.make_aware(datetime(selected_year, 12, 31, 23, 59, 59, 999999))

    sales_query = Sale.objects.filter(branch__company=company, created_at__range=(start_date, end_date))
    stock_query = InventoryStock.objects.filter(branch__company=company)
    cash_moves_query = CashMovement.objects.filter(
        created_at__range=(start_date, end_date),
        cash_session__cash_register__branch__company=company,
    )

    if user.branch:
        sales_query = sales_query.filter(branch=user.branch)
        stock_query = stock_query.filter(branch=user.branch)
        cash_moves_query = cash_moves_query.filter(cash_session__cash_register__branch=user.branch)
    elif branch_id:
        sales_query = sales_query.filter(branch_id=branch_id)
        stock_query = stock_query.filter(branch_id=branch_id)
        cash_moves_query = cash_moves_query.filter(cash_session__cash_register__branch_id=branch_id)

    total_revenue = sales_query.aggregate(total_sum=Sum('total'))['total_sum'] or Decimal('0')
    total_base_val = sales_query.aggregate(total_sum=Sum('subtotal'))['total_sum'] or Decimal('0')
    details_query = SaleDetail.objects.filter(sale__in=sales_query)
    total_cost = Decimal('0')
    for d in details_query:
        total_cost += Decimal(d.quantity) * Decimal(d.cost)
    total_profit = Decimal(total_base_val) - total_cost

    payment_methods_query = Payment.objects.filter(sale__in=sales_query).values('payment_method').annotate(
        count=Count('id'),
        total=Sum('amount')
    )
    payment_methods = []
    method_choices = dict(Payment.PAYMENT_METHODS)
    for pm in payment_methods_query:
        payment_methods.append({
            'get_method_display': method_choices.get(pm['payment_method'], pm['payment_method']),
            'count': pm['count'],
            'total': pm['total'] or 0
        })

    out_of_stock = stock_query.filter(stock=0).select_related('product', 'branch')
    recent_cash_movements = cash_moves_query.select_related('cash_session__cash_register__branch', 'user')[:10]
    branches = Branch.objects.filter(company=company)

    monthly_sales = list(
        sales_query.annotate(month=TruncMonth('created_at'))
        .values('month')
        .annotate(
            total=Sum('total'),
            subtotal=Sum('subtotal'),
            sales_count=Count('id'),
        )
        .order_by('month')
    )
    sales_by_month = {row['month'].month: row for row in monthly_sales if row.get('month')}

    monthly_cost_rows = (
        details_query.annotate(month=TruncMonth('sale__created_at'))
        .values('month')
        .annotate(
            cost_total=Sum(
                ExpressionWrapper(
                    F('quantity') * F('cost'),
                    output_field=DecimalField(max_digits=14, decimal_places=2),
                )
            )
        )
    )
    cost_by_month = {row['month'].month: (row['cost_total'] or Decimal('0')) for row in monthly_cost_rows if row.get('month')}

    month_names = ['Ene', 'Feb', 'Mar', 'Abr', 'May', 'Jun', 'Jul', 'Ago', 'Sep', 'Oct', 'Nov', 'Dic']
    monthly_rows = []
    chart_labels = []
    chart_totals = []
    chart_growth = []
    prev_total = None
    best_month = None
    last_growth = None
    total_sales_count = 0

    for month_num, month_name in enumerate(month_names, start=1):
        row = sales_by_month.get(month_num)
        month_total = Decimal(row['total'] or 0) if row else Decimal('0')
        month_subtotal = Decimal(row['subtotal'] or 0) if row else Decimal('0')
        month_count = int(row['sales_count'] or 0) if row else 0
        month_cost = cost_by_month.get(month_num, Decimal('0'))
        month_profit = month_subtotal - month_cost
        avg_ticket = (month_total / month_count) if month_count else Decimal('0')

        if prev_total is None or prev_total == 0:
            growth_pct = None
            growth_delta = None
        else:
            growth_delta = month_total - prev_total
            growth_pct = (growth_delta / prev_total) * Decimal('100')

        monthly_rows.append({
            'month_num': month_num,
            'month_name': month_name,
            'total': month_total,
            'profit': month_profit,
            'sales_count': month_count,
            'avg_ticket': avg_ticket,
            'growth_pct': growth_pct,
            'growth_delta': growth_delta,
        })

        chart_labels.append(month_name)
        chart_totals.append(float(month_total))
        chart_growth.append(float(round(growth_pct, 2)) if growth_pct is not None else None)
        total_sales_count += month_count

        if month_count > 0 and (best_month is None or month_total > best_month['total']):
            best_month = monthly_rows[-1]
        if growth_pct is not None and month_count > 0:
            last_growth = monthly_rows[-1]
        prev_total = month_total

    chart_payload = {
        'labels': chart_labels,
        'totals': chart_totals,
        'growth': chart_growth,
        'year': selected_year,
    }

    year_options = list(range(today.year - 4, today.year + 2))
    if selected_year not in year_options:
        year_options.append(selected_year)
        year_options.sort()

    context = {
        'selected_year': selected_year,
        'year_options': year_options,
        'current_branch': branch_id,
        'total_revenue': total_revenue,
        'total_cost': total_cost,
        'total_profit': total_profit,
        'total_sales_count': total_sales_count,
        'avg_ticket': (total_revenue / total_sales_count) if total_sales_count else Decimal('0'),
        'best_month': best_month,
        'last_growth': last_growth,
        'payment_methods': payment_methods,
        'out_of_stock': out_of_stock,
        'recent_cash_movements': recent_cash_movements,
        'branches': branches,
        'monthly_rows': monthly_rows,
        'chart_payload_json': json.dumps(chart_payload),
    }
    return render(request, 'reports/reports_dashboard.html', context)

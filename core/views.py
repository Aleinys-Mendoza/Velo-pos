from django.shortcuts import render
from django.contrib.auth.decorators import login_required
from django.db.models import Sum, Q, Count
from django.utils import timezone
from datetime import timedelta
from sales.models import Sale, SaleDetail
from inventory.models import InventoryStock, StockMovement
from cash.models import CashSession
from accounts.models import UserActivityLog
from django.db import models

@login_required
def dashboard(request):
    user = request.user
    branch = user.branch
    company = user.company

    # Date ranges
    today = timezone.localdate()
    start_of_today = timezone.make_aware(timezone.datetime.combine(today, timezone.datetime.min.time()))
    end_of_today = timezone.make_aware(timezone.datetime.combine(today, timezone.datetime.max.time()))

    # Context filters based on user sucursal or company admin status
    sales_query = Sale.objects.filter(created_at__range=(start_of_today, end_of_today))
    stock_query = InventoryStock.objects.all()
    logs_query = UserActivityLog.objects.all()

    if branch:
        sales_query = sales_query.filter(branch=branch)
        stock_query = stock_query.filter(branch=branch)
        # Only show logs for users in the same branch
        logs_query = logs_query.filter(user__branch=branch)
    elif company:
        # Global company admin
        sales_query = sales_query.filter(branch__company=company)
        stock_query = stock_query.filter(branch__company=company)
        logs_query = logs_query.filter(user__role__company=company)

    # 1. Total sales count today
    today_sales_count = sales_query.count()

    # 2. Total revenue today
    today_revenue_val = sales_query.aggregate(total_sum=Sum('total'))['total_sum'] or 0.00
    today_revenue = f"{today_revenue_val:,.0f}"

    # 3. Products with low stock
    low_stock_count = stock_query.filter(stock__lte=models.F('min_stock')).count()

    # 4. Profit Margin today (Revenue - purchase cost)
    # We sum the quantity * (price - cost) for all details of today's sales
    details_query = SaleDetail.objects.filter(sale__in=sales_query)
    today_profit_val = 0.00
    for detail in details_query:
        today_profit_val += float(detail.quantity) * (float(detail.price) - float(detail.cost))
    today_profit = f"{today_profit_val:,.0f}"

    # 5. Weekly Sales graph data (last 7 days)
    weekly_sales = []
    max_day_total = 0.01  # avoid divide by zero
    
    # Calculate for last 7 days
    for i in range(6, -1, -1):
        day_date = today - timedelta(days=i)
        day_start = timezone.make_aware(timezone.datetime.combine(day_date, timezone.datetime.min.time()))
        day_end = timezone.make_aware(timezone.datetime.combine(day_date, timezone.datetime.max.time()))
        
        day_sales = Sale.objects.filter(created_at__range=(day_start, day_end))
        if branch:
            day_sales = day_sales.filter(branch=branch)
        elif company:
            day_sales = day_sales.filter(branch__company=company)
            
        day_total = float(day_sales.aggregate(total_sum=Sum('total'))['total_sum'] or 0.00)
        if day_total > max_day_total:
            max_day_total = day_total
            
        weekly_sales.append({
            'label': day_date.strftime('%a'), # Mon, Tue...
            'total': f"{day_total:,.0f}",
            'value': day_total
        })

    # Add percentages for SVG bars
    for day in weekly_sales:
        day['percentage'] = int((day['value'] / max_day_total) * 100)

    # 6. Low stock items detail list
    low_stock_items = stock_query.filter(stock__lte=models.F('min_stock')).select_related('product', 'branch')[:5]

    # 7. Recent System Logs
    recent_logs = logs_query.select_related('user')[:8]

    # 8. Active cash register session for the current user
    active_session = None
    if branch:
        active_session = CashSession.objects.filter(
            cash_register__branch=branch,
            user=user,
            status='OPEN'
        ).first()

    context = {
        'today_sales_count': today_sales_count,
        'today_revenue': today_revenue,
        'low_stock_count': low_stock_count,
        'today_profit': today_profit,
        'weekly_sales': weekly_sales,
        'low_stock_items': low_stock_items,
        'recent_logs': recent_logs,
        'active_session': active_session,
    }

    return render(request, 'dashboard.html', context)
# Import models to resolve NameError


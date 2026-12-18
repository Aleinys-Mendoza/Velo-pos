from django.contrib import admin
from django.urls import path, re_path
from django.contrib.auth import views as auth_views
from django.conf import settings
from django.conf.urls.static import static
from django.views.static import serve

# Views imports
from core import views as core_views
from inventory import views as inventory_views
from sales import views as sales_views
from purchases import views as purchases_views
from cash import views as cash_views
from reports import views as reports_views
from accounts import views as accounts_views

urlpatterns = [
    path('admin/', admin.site.urls),

    # Auth
    path('login/', auth_views.LoginView.as_view(), name='login'),
    path('logout/', auth_views.LogoutView.as_view(), name='logout'),

    # User Profile
    path('profile/', accounts_views.profile, name='profile'),

    # Core Dashboard
    path('', core_views.dashboard, name='dashboard'),

    # Inventory - Products
    path('inventory/products/', inventory_views.product_list, name='product_list'),
    path('inventory/products/create/', inventory_views.product_create, name='product_create'),
    path('inventory/products/edit/<int:pk>/', inventory_views.product_edit, name='product_edit'),
    path('inventory/products/toggle/<int:pk>/', inventory_views.product_toggle, name='product_toggle'),
    path('inventory/products/label/<int:pk>/', inventory_views.product_label, name='product_label'),
    path('inventory/products/label/<int:pk>/download/', inventory_views.product_label_download, name='product_label_download'),

    # Inventory - Categories
    path('inventory/categories/', inventory_views.category_list, name='category_list'),
    path('inventory/categories/create/', inventory_views.category_create, name='category_create'),
    path('inventory/categories/toggle/<int:pk>/', inventory_views.category_toggle, name='category_toggle'),

    # Inventory - Stock Adjustment
    path('inventory/stock/', inventory_views.stock_adjustment, name='stock_adjustment'),

    # Sales & POS
    path('sales/pos/', sales_views.pos, name='pos'),
    path('sales/checkout/', sales_views.checkout, name='checkout'),
    path('sales/invoice/<int:sale_id>/', sales_views.invoice, name='invoice'),
    path('sales/customers/', sales_views.customer_list, name='customer_list'),
    path('sales/history/', sales_views.sale_list, name='sale_list'),
    path('sales/history/<int:sale_id>/', sales_views.sale_detail, name='sale_detail'),

    # Purchases & Suppliers
    path('purchases/', purchases_views.purchase_list, name='purchase_list'),
    path('purchases/create/', purchases_views.purchase_create, name='purchase_create'),
    path('purchases/suppliers/', purchases_views.supplier_list, name='supplier_list'),

    # Cash register control
    path('cash/', cash_views.cash_control, name='cash_control'),
    path('cash/open/', cash_views.cash_open, name='cash_open'),
    path('cash/close/<int:session_id>/', cash_views.cash_close, name='cash_close'),
    path('cash/movement/<int:session_id>/', cash_views.cash_movement, name='cash_movement'),

    # Reports
    path('reports/', reports_views.reports_dashboard, name='reports_dashboard'),
]

# Serve media files (dev + prod con volumen)
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
else:
    urlpatterns += [re_path(r'^media/(?P<path>.*)$', serve, {'document_root': settings.MEDIA_ROOT})]

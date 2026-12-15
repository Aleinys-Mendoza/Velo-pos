from django.shortcuts import render, get_object_or_404, redirect
from django.db import transaction
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Q
from inventory.models import Product, Category, InventoryStock, StockMovement
from inventory.forms import ProductForm
from accounts.models import Branch
from accounts.utils import log_activity, demo_expiration_required, permission_required
from django.http import HttpResponse
from django.urls import reverse
from io import BytesIO
import base64
from barcode import Code128
from barcode.writer import ImageWriter
from django.utils.crypto import get_random_string


def _generate_unique_code(company):
    for _ in range(20):
        code = f"P{get_random_string(8, allowed_chars='0123456789').upper()}"
        if not Product.objects.filter(company=company, code=code).exists():
            return code
    last = Product.objects.filter(company=company).order_by('-id').first()
    return f"P{((last.id + 1) if last else 1):08d}"


def _barcode_value(product):
    return (product.barcode or product.code or '').strip()


def _make_barcode_base64(value):
    buffer = BytesIO()
    Code128(value, writer=ImageWriter()).write(buffer, options={
        'module_width': 0.4,
        'module_height': 10.0,
        'font_size': 10,
        'text_distance': 3.0,
        'quiet_zone': 2.0,
        'write_text': True,
    })
    return base64.b64encode(buffer.getvalue()).decode()


@login_required
@permission_required('view_products')
def product_list(request):
    user = request.user
    company = user.company

    if not company:
        messages.error(request, "El usuario no tiene una empresa asignada.")
        return redirect('dashboard')

    query = request.GET.get('q', '')
    category_id = request.GET.get('category', '')

    products = Product.objects.filter(company=company).prefetch_related('stocks__branch')

    if query:
        products = products.filter(
            Q(name__icontains=query) |
            Q(code__icontains=query) |
            Q(barcode__icontains=query)
        )

    if category_id:
        products = products.filter(category_id=category_id)

    categories = Category.objects.filter(company=company, is_active=True)

    context = {
        'products': products,
        'categories': categories,
        'query': query,
        'current_category': category_id,
    }
    return render(request, 'inventory/product_list.html', context)


@login_required
@permission_required('create_product')
@demo_expiration_required
def product_create(request):
    user = request.user
    company = user.company

    if not company:
        messages.error(request, "El usuario no tiene una empresa asignada.")
        return redirect('product_list')

    branches = Branch.objects.filter(company=company)

    if request.method == 'POST':
        form = ProductForm(request.POST, request.FILES)
        form.instance.company = company
        if form.is_valid():
            product = form.save(commit=False)
            product.company = company
            if not product.code:
                product.code = _generate_unique_code(company)
            if not product.barcode:
                product.barcode = product.code
            product.save()

            # Save initial stock per branch
            for branch in branches:
                stock_val = int(request.POST.get(f'stock_{branch.id}', 0))
                min_stock_val = int(request.POST.get(f'min_stock_{branch.id}', 5))

                InventoryStock.objects.create(
                    branch=branch,
                    product=product,
                    stock=stock_val,
                    min_stock=min_stock_val
                )

                if stock_val > 0:
                    StockMovement.objects.create(
                        branch=branch,
                        product=product,
                        movement_type='ADJUSTMENT_ADD',
                        quantity=stock_val,
                        reason="Inventario inicial al crear producto",
                        user=user
                    )

            log_activity(user, f"Creó el producto {product.name} ({product.code})", request)
            messages.success(request, f"Producto {product.name} creado correctamente. Código: {product.code}")
            return redirect(reverse('product_label', args=[product.id]))
    else:
        form = ProductForm()

    context = {
        'form': form,
        'branches': branches,
        'categories': Category.objects.filter(company=company, is_active=True)
    }
    return render(request, 'inventory/product_form.html', context)


@login_required
@permission_required('edit_product')
@demo_expiration_required
def product_edit(request, pk):
    user = request.user
    company = user.company
    product = get_object_or_404(Product, pk=pk, company=company)

    if request.method == 'POST':
        form = ProductForm(request.POST, request.FILES, instance=product)
        if form.is_valid():
            product = form.save(commit=False)
            if not product.code:
                product.code = _generate_unique_code(company)
            if not product.barcode:
                product.barcode = product.code
            product.save()
            log_activity(user, f"Editó el producto {product.name} ({product.code})", request)
            messages.success(request, f"Producto {product.name} modificado correctamente.")
            return redirect('product_list')
    else:
        form = ProductForm(instance=product)

    context = {
        'form': form,
        'object': product,
        'categories': Category.objects.filter(company=company, is_active=True)
    }
    return render(request, 'inventory/product_form.html', context)


@login_required
@permission_required('delete_product')
def product_toggle(request, pk):
    if request.method == 'POST':
        user = request.user
        product = get_object_or_404(Product, pk=pk, company=user.company)
        product.is_active = not product.is_active
        product.save()

        status = "activó" if product.is_active else "desactivó"
        log_activity(user, f"Modificó estado ({status}) del producto {product.name}", request)
        messages.success(request, f"Producto {product.name} {status} correctamente.")

    return redirect('product_list')


# Categories list & creation views
@login_required
@permission_required('manage_categories')
def category_list(request):
    user = request.user
    company = user.company
    categories = Category.objects.filter(company=company)
    return render(request, 'inventory/category_list.html', {'categories': categories})


@login_required
@permission_required('manage_categories')
def category_create(request):
    user = request.user
    company = user.company
    if request.method == 'POST':
        name = request.POST.get('name')
        description = request.POST.get('description', '')
        if name:
            category = Category.objects.create(company=company, name=name, description=description)
            log_activity(user, f"Creó la categoría {category.name}", request)
            messages.success(request, "Categoría creada correctamente.")
        return redirect('category_list')
    return render(request, 'inventory/category_form.html')


@login_required
@permission_required('manage_categories')
def category_toggle(request, pk):
    if request.method == 'POST':
        user = request.user
        category = get_object_or_404(Category, pk=pk, company=user.company)
        category.is_active = not category.is_active
        category.save()
        status = "activó" if category.is_active else "desactivó"
        log_activity(user, f"Modificó estado ({status}) de la categoría {category.name}", request)
        messages.success(request, f"Categoría {category.name} {status} correctamente.")
    return redirect('category_list')


@login_required
@permission_required('manage_stock')
@demo_expiration_required
@transaction.atomic
def stock_adjustment(request):
    """Vista para ajustar manualmente el stock de un producto en una sucursal."""
    user = request.user
    company = user.company

    if not company:
        messages.error(request, "El usuario no tiene una empresa asignada.")
        return redirect('dashboard')

    if request.method == 'POST':
        product_id = request.POST.get('product_id')
        branch_id = request.POST.get('branch_id')
        movement_type = request.POST.get('movement_type')
        quantity = int(request.POST.get('quantity', 0))
        reason = request.POST.get('reason', '').strip()

        if quantity <= 0:
            messages.error(request, "La cantidad debe ser mayor a cero.")
            return redirect('stock_adjustment')

        product = get_object_or_404(Product, id=product_id, company=company)
        branch = get_object_or_404(Branch, id=branch_id, company=company)
        try:
            inv_stock = InventoryStock.objects.select_for_update().get(branch=branch, product=product)
        except InventoryStock.DoesNotExist:
            inv_stock = InventoryStock.objects.create(branch=branch, product=product, stock=0, min_stock=5)

        if movement_type in ('ADJUSTMENT_SUB', 'DAMAGED'):
            if inv_stock.stock < quantity:
                messages.error(request, f"Stock insuficiente. Stock actual: {inv_stock.stock}.")
                return redirect('stock_adjustment')
            inv_stock.stock -= quantity
        else:
            inv_stock.stock += quantity

        inv_stock.save(update_fields=['stock'])

        StockMovement.objects.create(
            branch=branch,
            product=product,
            movement_type=movement_type,
            quantity=quantity,
            reason=reason or f"Ajuste manual por {user.get_full_name() or user.username}",
            user=user
        )

        log_activity(user, f"Ajustó stock de {product.name} ({movement_type}: {quantity} uds) en {branch.name}", request)
        messages.success(request, f"Stock ajustado correctamente. Nuevo stock: {inv_stock.stock} uds.")
        return redirect('stock_adjustment')

    # Filter branches
    if user.branch:
        branches = Branch.objects.filter(id=user.branch.id)
    else:
        branches = Branch.objects.filter(company=company)

    products = Product.objects.filter(company=company, is_active=True).prefetch_related('stocks')
    movement_types = StockMovement.MOVEMENT_TYPES

    # Recent stock movements
    movements_query = StockMovement.objects.filter(
        branch__company=company
    ).select_related('product', 'branch', 'user').order_by('-created_at')

    if user.branch:
        movements_query = movements_query.filter(branch=user.branch)

    paginator = Paginator(movements_query, 20)
    page_number = request.GET.get('page')
    movements_page = paginator.get_page(page_number)

    context = {
        'branches': branches,
        'products': products,
        'movement_types': movement_types,
        'movements_page': movements_page,
    }
    return render(request, 'inventory/stock_adjustment.html', context)

@login_required
@permission_required('view_products')
def product_label(request, pk):
    user = request.user
    company = user.company
    product = get_object_or_404(Product, pk=pk, company=company)
    barcode_value = _barcode_value(product)
    barcode_base64 = _make_barcode_base64(barcode_value)
    return render(request, 'inventory/product_label.html', {
        'product': product,
        'barcode_base64': barcode_base64,
        'barcode_value': barcode_value,
    })


@login_required
@permission_required('view_products')
def product_label_download(request, pk):
    user = request.user
    company = user.company
    product = get_object_or_404(Product, pk=pk, company=company)
    barcode_value = _barcode_value(product)
    buffer = BytesIO()
    Code128(barcode_value, writer=ImageWriter()).write(buffer, options={
        'module_width': 0.4,
        'module_height': 10.0,
        'font_size': 10,
        'text_distance': 3.0,
        'quiet_zone': 2.0,
        'write_text': True,
    })
    buffer.seek(0)
    response = HttpResponse(buffer.getvalue(), content_type='image/png')
    response['Content-Disposition'] = f'attachment; filename="etiqueta-{product.code}.png"'
    return response


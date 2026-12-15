from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db import transaction
from purchases.models import Supplier, Purchase, PurchaseDetail
from inventory.models import Product, InventoryStock, StockMovement
from accounts.models import Branch
from accounts.utils import log_activity, demo_expiration_required, permission_required

@login_required
@permission_required('manage_purchases')
def purchase_list(request):
    user = request.user
    company = user.company
    
    if not company:
        messages.error(request, "El usuario no tiene una empresa asignada.")
        return redirect('dashboard')

    purchases = Purchase.objects.filter(branch__company=company).select_related('supplier', 'branch', 'user')
    return render(request, 'purchases/purchase_list.html', {'purchases': purchases})

@login_required
@permission_required('manage_purchases')
@demo_expiration_required
@transaction.atomic
def purchase_create(request):
    user = request.user
    company = user.company
    
    if not company:
        messages.error(request, "El usuario no tiene una empresa asignada.")
        return redirect('purchase_list')

    branches = Branch.objects.filter(company=company)
    suppliers = Supplier.objects.filter(company=company, is_active=True)
    products = Product.objects.filter(company=company, is_active=True)

    if request.method == 'POST':
        branch_id = request.POST.get('branch')
        supplier_id = request.POST.get('supplier')
        
        # We will parse items from form post inputs
        # Standard dynamic list: product_ids, quantities, costs
        product_ids = request.POST.getlist('product_id[]')
        quantities = request.POST.getlist('quantity[]')
        costs = request.POST.getlist('cost[]')

        if not product_ids:
            messages.error(request, "Debe agregar al menos un producto a la compra.")
            return redirect('purchase_create')

        branch = get_object_or_404(Branch, id=branch_id, company=company)
        supplier = get_object_or_404(Supplier, id=supplier_id, company=company)

        # Create Purchase
        purchase = Purchase.objects.create(
            branch=branch,
            supplier=supplier,
            user=user,
            total=0.00
        )

        total_purchase = 0.00

        for i in range(len(product_ids)):
            prod_id = product_ids[i]
            qty = int(quantities[i])
            cost_unit = float(costs[i])
            if qty <= 0 or cost_unit < 0:
                transaction.set_rollback(True)
                messages.error(request, "Cantidad/costo inválidos en la compra.")
                return redirect('purchase_create')
            subtotal_item = qty * cost_unit

            product = get_object_or_404(Product, id=prod_id, company=company)

            # Create PurchaseDetail
            PurchaseDetail.objects.create(
                purchase=purchase,
                product=product,
                quantity=qty,
                unit_cost=cost_unit,
                subtotal=subtotal_item
            )

            # Update Product cost price to the latest purchase cost
            product.purchase_price = cost_unit
            product.save()

            # Increment stock in InventoryStock
            inv_stock, created = InventoryStock.objects.get_or_create(
                branch=branch,
                product=product,
                defaults={'stock': 0, 'min_stock': 5}
            )
            inv_stock.stock += qty
            inv_stock.save()

            # Record StockMovement
            StockMovement.objects.create(
                branch=branch,
                product=product,
                movement_type='INPUT_PURCHASE',
                quantity=qty,
                reason=f"Ingreso de mercancía por compra #{purchase.id}",
                user=user
            )

            total_purchase += subtotal_item

        # Update purchase total
        purchase.total = total_purchase
        purchase.save()

        log_activity(user, f"Registró la compra #{purchase.id} al proveedor {supplier.name} por ${total_purchase:,.0f}", request)
        messages.success(request, f"Compra #{purchase.id} registrada e ingresada al inventario correctamente.")
        return redirect('purchase_list')

    context = {
        'branches': branches,
        'suppliers': suppliers,
        'products': products
    }
    return render(request, 'purchases/purchase_form.html', context)

@login_required
@permission_required('manage_purchases')
def supplier_list(request):
    user = request.user
    company = user.company
    if not company:
        messages.error(request, "El usuario no tiene una empresa asignada.")
        return redirect('dashboard')

    suppliers = Supplier.objects.filter(company=company)

    if request.method == 'POST':
        name = request.POST.get('name')
        tax_id = request.POST.get('tax_id', '')
        phone = request.POST.get('phone', '')
        email = request.POST.get('email', '')
        address = request.POST.get('address', '')
        
        if name:
            sup = Supplier.objects.create(
                company=company,
                name=name,
                tax_id=tax_id,
                phone=phone,
                email=email,
                address=address
            )
            log_activity(user, f"Creó el proveedor {sup.name}", request)
            messages.success(request, f"Proveedor {sup.name} registrado correctamente.")
            return redirect('supplier_list')

    context = {
        'suppliers': suppliers
    }
    return render(request, 'purchases/supplier_list.html', context)

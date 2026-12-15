/**
 * Point of Sale (POS) Client Controller
 */
document.addEventListener('DOMContentLoaded', () => {
    // Check if we are on the POS screen
    const posContainer = document.querySelector('.pos-layout');
    if (!posContainer) return;

    // State Variables
    let products = [];
    let cart = [];
    let activeCategory = 'all';
    let searchQuery = '';

    // DOM Elements
    const searchInput = document.getElementById('posSearch');
    const categoryTabs = document.querySelectorAll('.pos-category-tab');
    const productsGrid = document.getElementById('productsGrid');
    const cartList = document.getElementById('cartList');
    const cartCount = document.getElementById('cartCount');
    const subtotalEl = document.getElementById('posSubtotal');
    const discountEl = document.getElementById('posDiscount');
    const taxEl = document.getElementById('posTax');
    const totalEl = document.getElementById('posTotal');
    const checkoutBtn = document.getElementById('checkoutBtn');
    const customerSelect = document.getElementById('posCustomer');
    const discountInput = document.getElementById('posDiscountInput');
    const taxRateInput = document.getElementById('posTaxRateInput');

    // Payment Modal Elements
    const payTotalEl = document.getElementById('payModalTotal');
    const payMethodSelect = document.getElementById('payMethod');
    const amountPaidInput = document.getElementById('amountPaid');
    const refNumInput = document.getElementById('referenceNumber');
    const changeEl = document.getElementById('payChange');
    const submitSaleBtn = document.getElementById('submitSaleBtn');

    // Bootstrap data from JSON Script Tag
    const productsDataEl = document.getElementById('products-json');
    if (productsDataEl) {
        try {
            products = JSON.parse(productsDataEl.textContent);
        } catch (e) {
            console.error("Error parsing product JSON data", e);
        }
    }

    // Initialize POS
    renderProducts();
    updateCartUI();

    // Event Listeners: Category Filtering
    categoryTabs.forEach(tab => {
        tab.addEventListener('click', () => {
            categoryTabs.forEach(t => t.classList.remove('active'));
            tab.classList.add('active');
            activeCategory = tab.dataset.category;
            renderProducts();
        });
    });

    // Event Listeners: Product Search
    if (searchInput) {
        searchInput.addEventListener('input', (e) => {
            searchQuery = e.target.value.toLowerCase().trim();
            renderProducts();
        });

        searchInput.addEventListener('keydown', (e) => {
            if (e.key !== 'Enter') return;
            e.preventDefault();
            const q = searchInput.value.trim().toLowerCase();
            if (!q) return;
            const match = products.find(p =>
                (p.code && p.code.toLowerCase() === q) ||
                (p.barcode && p.barcode.toLowerCase() === q)
            );
            if (match) {
                addToCart(match);
                searchInput.value = '';
                searchQuery = '';
                renderProducts();
                searchInput.focus();
            } else {
                const filtered = products.filter(p => {
                    const matchesCategory = (activeCategory === 'all' || p.category_id == activeCategory);
                    const matchesSearch = (p.name.toLowerCase().includes(q) || (p.code && p.code.toLowerCase().includes(q)) || (p.barcode && p.barcode.toLowerCase().includes(q)));
                    return matchesCategory && matchesSearch;
                });
                if (filtered.length === 1) {
                    addToCart(filtered[0]);
                    searchInput.value = '';
                    searchQuery = '';
                    renderProducts();
                    searchInput.focus();
                }
            }
        });
    }

    // Event Listeners: Discount Adjustment
    if (discountInput) {
        discountInput.addEventListener('input', () => {
            updateCartUI();
        });
    }
    if (taxRateInput) {
        taxRateInput.addEventListener('input', () => {
            updateCartUI();
        });
    }

    // Helper: Render product grid matching current filters
    function renderProducts() {
        productsGrid.innerHTML = '';
        const filtered = products.filter(p => {
            const matchesCategory = (activeCategory === 'all' || p.category_id == activeCategory);
            const matchesSearch = (p.name.toLowerCase().includes(searchQuery) || p.code.toLowerCase().includes(searchQuery) || (p.barcode && p.barcode.includes(searchQuery)));
            return matchesCategory && matchesSearch ;
        });

        if (filtered.length === 0) {
            productsGrid.innerHTML = `<div style="grid-column: 1/-1; text-align: center; padding: 40px; color: var(--text-muted);">No se encontraron productos.</div>`;
            return;
        }

        filtered.forEach(product => {
            const card = document.createElement('div');
            card.className = 'pos-product-card';
            card.dataset.id = product.id;

            const isLowStock = product.stock <= product.min_stock;
            const stockClass = isLowStock ? 'pos-product-stock low-stock' : 'pos-product-stock';
            
            // Format currency in COP or typical local currency (we'll format simply with $)
            const priceFormatted = new Intl.NumberFormat('es-CO', { style: 'currency', currency: 'COP', minimumFractionDigits: 0 }).format(product.sale_price);

            card.innerHTML = `
                <div class="pos-product-image">
                    ${product.image_url ? `<img src="${product.image_url}" alt="${product.name}">` : `
                        <svg width="40" height="40" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" style="color: var(--text-muted); opacity: 0.5;">

                        </svg>
                    `}
                </div>
                <div class="pos-product-info">
                    <div class="pos-product-name" title="${product.name}">${product.name}</div>
                    <div class="pos-product-code">${product.code}</div>
                    <div class="pos-product-footer">
                        <span class="pos-product-price">${priceFormatted}</span>
                        <span class="${stockClass}">Stock: ${product.stock}</span>
                    </div>
                </div>
            `;

            card.addEventListener('click', () => {
                addToCart(product);
            });

            productsGrid.appendChild(card);
        });
    }

    // Cart Operations: Add
    function addToCart(product) {
        if (product.stock <= 0) {
            iziToast.warning({
                message: '¡Producto agotado en esta sucursal!',
                messageColor: '#ffffff',
                position: 'topRight',
                timeout: 4000,
                closeOnClick: true,
                pauseOnHover: true,
                progressBar: true,
                transitionIn: 'fadeInUp',
                transitionOut: 'fadeOut'
            });
            return;
        }

        const existing = cart.find(item => item.id === product.id);
        if (existing) {
            if (existing.qty >= product.stock) {
                iziToast.warning({
                    message: 'No hay más unidades disponibles en stock.',
                    messageColor: '#ffffff',
                    position: 'topRight',
                    timeout: 4000,
                    closeOnClick: true,
                    pauseOnHover: true,
                    progressBar: true,
                    transitionIn: 'fadeInUp',
                    transitionOut: 'fadeOut'
                });
                return;
            }
            existing.qty += 1;
        } else {
            cart.push({
                id: product.id,
                name: product.name,
                price: parseFloat(product.sale_price),
                cost: parseFloat(product.purchase_price),
                stock: product.stock,
                qty: 1,
                discount: 0
            });
        }
        updateCartUI();
    }

    // Cart Operations: Remove
    window.removeFromCart = function(productId) {
        cart = cart.filter(item => item.id !== productId);
        updateCartUI();
    };

    // Cart Operations: Change Qty
    window.adjustQty = function(productId, delta) {
        const item = cart.find(item => item.id === productId);
        if (!item) return;

        const newQty = item.qty + delta;
        if (newQty <= 0) {
            removeFromCart(productId);
            return;
        }
        if (newQty > item.stock) {
            iziToast.warning({
                message: 'Límite de stock disponible alcanzado.',
                messageColor: '#ffffff',
                position: 'topRight',
                timeout: 4000,
                closeOnClick: true,
                pauseOnHover: true,
                progressBar: true,
                transitionIn: 'fadeInUp',
                transitionOut: 'fadeOut'
            });
            return;
        }
        item.qty = newQty;
        updateCartUI();
    };

    window.setLineDiscount = function(productId, value) {
        const item = cart.find(item => item.id === productId);
        if (!item) return;
        let amount = parseFloat(value);
        if (isNaN(amount) || amount < 0) amount = 0;
        const max = item.price * item.qty;
        if (amount > max) amount = max;
        item.discount = amount;
        updateCartUI();
    };

    // Helper: Compute Cart totals
    function updateCartUI() {
        cartList.innerHTML = '';
        let totalItems = 0;
        let subtotal = 0;

        if (cart.length === 0) {
            cartList.innerHTML = `<div style="text-align: center; padding: 40px 0; color: var(--text-muted); font-size: 13px;">El carrito está vacío. Agrega productos de la izquierda.</div>`;
            checkoutBtn.disabled = true;
            cartCount.textContent = '0';
            subtotalEl.textContent = '$0';
            discountEl.textContent = '-$0';
            taxEl.textContent = '$0';
            totalEl.textContent = '$0';
            return;
        }

        checkoutBtn.disabled = false;

        cart.forEach(item => {
            totalItems += item.qty;
            const lineBase = item.price * item.qty;
            const lineDisc = Math.min(Math.max(parseFloat(item.discount) || 0, 0), lineBase);
            const itemSubtotal = lineBase - lineDisc;
            subtotal += itemSubtotal;

            const priceFormatted = new Intl.NumberFormat('es-CO', { style: 'currency', currency: 'COP', minimumFractionDigits: 0 }).format(item.price);
            const subtotalFormatted = new Intl.NumberFormat('es-CO', { style: 'currency', currency: 'COP', minimumFractionDigits: 0 }).format(itemSubtotal);

            const row = document.createElement('div');
            row.className = 'pos-cart-item';
            row.innerHTML = `
                <div class="pos-cart-item-details">
                    <div class="pos-cart-item-name">${item.name}</div>
                    <div class="pos-cart-item-price">${priceFormatted}</div>
                    <div style="margin-top:4px;display:flex;align-items:center;gap:6px;font-size:11px;color:var(--text-muted);">
                        <span>Desc $</span>
                        <input type="number" min="0" step="100" value="${item.discount || 0}" onchange="setLineDiscount(${item.id}, this.value)" style="width:72px;padding:2px 4px;font-size:11px;border:1px solid var(--border-color);border-radius:6px;">
                    </div>
                </div>
                <div class="pos-cart-item-qty">
                    <button class="pos-qty-btn" onclick="adjustQty(${item.id}, -1)">-</button>
                    <input type="text" class="pos-qty-input" value="${item.qty}" readonly>
                    <button class="pos-qty-btn" onclick="adjustQty(${item.id}, 1)">+</button>
                </div>
                <div class="pos-cart-item-subtotal">${subtotalFormatted}</div>
                <button class="pos-cart-item-remove" onclick="removeFromCart(${item.id})">
                    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                        <polyline points="3 6 5 6 21 6"></polyline>
                        <path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"></path>
                    </svg>
                </button>
            `;
            cartList.appendChild(row);
        });

        // Totals: precios con IVA incluido, descuento global en pesos
        const discountAmount = Math.max(0, parseFloat(discountInput.value) || 0);
        const taxRatePct = Math.max(0, parseFloat(taxRateInput ? taxRateInput.value : 19) || 0);
        const safeDiscount = Math.min(discountAmount, subtotal);
        const netTotal = subtotal - safeDiscount;
        const baseAmount = taxRatePct > 0 ? (netTotal / (1 + (taxRatePct / 100))) : netTotal;
        const taxAmount = netTotal - baseAmount;

        cartCount.textContent = totalItems;
        subtotalEl.textContent = new Intl.NumberFormat('es-CO', { style: 'currency', currency: 'COP', minimumFractionDigits: 0 }).format(baseAmount);
        discountEl.textContent = '-' + new Intl.NumberFormat('es-CO', { style: 'currency', currency: 'COP', minimumFractionDigits: 0 }).format(safeDiscount);
        taxEl.textContent = new Intl.NumberFormat('es-CO', { style: 'currency', currency: 'COP', minimumFractionDigits: 0 }).format(taxAmount);
        totalEl.textContent = new Intl.NumberFormat('es-CO', { style: 'currency', currency: 'COP', minimumFractionDigits: 0 }).format(netTotal);

        checkoutBtn.dataset.subtotal = baseAmount.toFixed(2);
        checkoutBtn.dataset.discount = safeDiscount.toFixed(2);
        checkoutBtn.dataset.tax = taxAmount.toFixed(2);
        checkoutBtn.dataset.total = netTotal.toFixed(2);
        checkoutBtn.dataset.taxRate = taxRatePct.toFixed(2);
    }

    // Checkout: Open Pay Modal
    checkoutBtn.addEventListener('click', () => {
        const grandTotalVal = parseFloat(checkoutBtn.dataset.total);
        payTotalEl.textContent = new Intl.NumberFormat('es-CO', { style: 'currency', currency: 'COP', minimumFractionDigits: 0 }).format(grandTotalVal);
        amountPaidInput.value = grandTotalVal.toFixed(0);
        amountPaidInput.focus();
        updateChange();
        window.ModalUtil.open('paymentModal');
    });

    // Modal change dynamic calculation
    function updateChange() {
        const grandTotalVal = parseFloat(checkoutBtn.dataset.total) || 0;
        const paidVal = parseFloat(amountPaidInput.value) || 0;
        const change = paidVal - grandTotalVal;
        
        if (change < 0) {
            changeEl.textContent = 'Monto insuficiente';
            changeEl.style.color = 'var(--color-danger)';
            submitSaleBtn.disabled = true;
        } else {
            changeEl.textContent = new Intl.NumberFormat('es-CO', { style: 'currency', currency: 'COP', minimumFractionDigits: 0 }).format(change);
            changeEl.style.color = 'var(--color-success-dark)';
            submitSaleBtn.disabled = false;
        }
    }

    amountPaidInput.addEventListener('input', updateChange);
    payMethodSelect.addEventListener('change', () => {
        if (payMethodSelect.value === 'CASH') {
            amountPaidInput.readOnly = false;
        } else {
            // Cards & Transfers usually pay exact amount
            amountPaidInput.value = parseFloat(checkoutBtn.dataset.total).toFixed(0);
            amountPaidInput.readOnly = true;
            updateChange();
        }
    });

    // AJAX Checkout Submission
    submitSaleBtn.addEventListener('click', () => {
        submitSaleBtn.disabled = true;
        submitSaleBtn.textContent = 'Procesando...';

        const checkoutData = {
            customer_id: customerSelect.value,
            discount: parseFloat(checkoutBtn.dataset.discount),
            tax_rate: parseFloat(checkoutBtn.dataset.taxRate || 0),
            payment_method: payMethodSelect.value,
            amount_paid: parseFloat(amountPaidInput.value),
            reference: refNumInput.value,
            items: cart.map(item => ({
                id: item.id,
                qty: item.qty,
                discount: parseFloat(item.discount) || 0
            }))
        };

        // CSRF Token Helper
        function getCookie(name) {
            let cookieValue = null;
            if (document.cookie && document.cookie !== '') {
                const cookies = document.cookie.split(';');
                for (let i = 0; i < cookies.length; i++) {
                    const cookie = cookies[i].trim();
                    if (cookie.substring(0, name.length + 1) === (name + '=')) {
                        cookieValue = decodeURIComponent(cookie.substring(name.length + 1));
                        break;
                    }
                }
            }
            return cookieValue;
        }
        const csrftoken = getCookie('csrftoken');

        fetch('/sales/checkout/', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'X-CSRFToken': csrftoken
            },
            body: JSON.stringify(checkoutData)
        })
        .then(response => response.json())
        .then(data => {
            if (data.success) {
                // Clear cart
                cart = [];
                updateCartUI();
                window.ModalUtil.close('paymentModal');

                // Success toast with print option
                iziToast.show({
                    title: '¡Venta realizada con éxito!',
                    message: 'El comprobante se generó correctamente.',
                    messageColor: '#ffffff',
                    position: 'topRight',
                    timeout: 8000,
                    color: 'green',
                    iconUrl: "data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='%23ffffff'><path d='M12 2C6.48 2 2 6.48 2 12s4.48 10 10 10 10-4.48 10-10S17.52 2 12 2zm-2 15l-5-5 1.41-1.41L10 14.17l7.59-7.59L19 8l-9 9z'/></svg>",
                    closeOnClick: true,
                    pauseOnHover: true,
                    progressBar: true,
                    transitionIn: 'fadeInUp',
                    transitionOut: 'fadeOut',
                    buttons: [
                        ['<button style="background:#ffffff;color:#16a34a;border:0;padding:8px 14px;font-size:13px;font-weight:600;border-radius:6px;cursor:pointer;">Imprimir</button>', function (instance, toast) {
                            window.open(`/sales/invoice/${data.sale_id}/?autoprint=1`, '_blank', 'width=420,height=700');
                            instance.hide({ transitionOut: 'fadeOut' }, toast, 'button');
                        }, false]
                    ],
                    onClosing: function() {
                        location.reload();
                    }
                });
            } else {
                iziToast.error({
                    message: 'Error al realizar la venta: ' + data.error,
                    messageColor: '#ffffff',
                    position: 'topRight',
                    timeout: 6000,
                    closeOnClick: true,
                    pauseOnHover: true,
                    progressBar: true,
                    transitionIn: 'fadeInUp',
                    transitionOut: 'fadeOut'
                });
                submitSaleBtn.disabled = false;
                submitSaleBtn.textContent = 'Confirmar Pago';
            }
        })
        .catch(error => {
            console.error('Checkout error:', error);
            iziToast.error({
                message: 'Ocurrió un error en el servidor al procesar el checkout.',
                messageColor: '#ffffff',
                position: 'topRight',
                timeout: 6000,
                closeOnClick: true,
                pauseOnHover: true,
                progressBar: true,
                transitionIn: 'fadeInUp',
                transitionOut: 'fadeOut'
            });
            submitSaleBtn.disabled = false;
            submitSaleBtn.textContent = 'Confirmar Pago';
        });
    });
});

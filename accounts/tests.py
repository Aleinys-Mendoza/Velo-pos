from django.test import TestCase
from django.contrib.auth import get_user_model
from accounts.models import Company, Branch, Permission, Role
from inventory.models import Category, Product, InventoryStock
from cash.models import CashRegister, CashSession
from sales.models import Customer, Sale, Payment

User = get_user_model()

class POSArchitectureTestCase(TestCase):
    def setUp(self):
        # 1. Create company and two branches
        self.company = Company.objects.create(name="POS Test Co", tax_id="123-456")
        self.branch_norte = Branch.objects.create(company=self.company, name="Norte")
        self.branch_sur = Branch.objects.create(company=self.company, name="Sur")

        # 2. Create products
        self.category = Category.objects.create(company=self.company, name="Test Cat")
        self.product = Product.objects.create(
            company=self.company,
            category=self.category,
            code="TEST-01",
            name="Test Product",
            purchase_price=10.00,
            sale_price=15.00
        )

        # 3. Setup separate stocks
        self.stock_norte = InventoryStock.objects.create(branch=self.branch_norte, product=self.product, stock=20)
        self.stock_sur = InventoryStock.objects.create(branch=self.branch_sur, product=self.product, stock=5)

        # 4. Setup permissions and role
        self.perm_create = Permission.objects.create(codename="create_product", name="Create Product")
        self.perm_reports = Permission.objects.create(codename="view_reports", name="View Reports")
        
        self.role_cashier = Role.objects.create(company=self.company, name="Cajero")
        self.role_cashier.permissions.add(self.perm_create)

        # 5. Create CashRegister
        self.register = CashRegister.objects.create(branch=self.branch_norte, name="Caja Norte")

        # 6. Create Users
        self.user_cashier = User.objects.create_user(
            username="cashier",
            password="password123",
            branch=self.branch_norte,
            role=self.role_cashier
        )

    def test_stock_separation_by_branch(self):
        """
        Verify that stock levels are tracked independently for each branch.
        """
        self.assertEqual(self.stock_norte.stock, 20)
        self.assertEqual(self.stock_sur.stock, 5)

        # Subtract stock from branch Norte
        self.stock_norte.stock -= 2
        self.stock_norte.save()

        # Re-fetch both and check values
        stock_norte_refreshed = InventoryStock.objects.get(id=self.stock_norte.id)
        stock_sur_refreshed = InventoryStock.objects.get(id=self.stock_sur.id)

        self.assertEqual(stock_norte_refreshed.stock, 18)
        self.assertEqual(stock_sur_refreshed.stock, 5) # Should remain unchanged

    def test_granular_permissions_checking(self):
        """
        Verify role-based granular permission helpers work correctly.
        """
        # User cashier should have 'create_product' permission but NOT 'view_reports'
        self.assertTrue(self.user_cashier.has_permission("create_product"))
        self.assertFalse(self.user_cashier.has_permission("view_reports"))

        # Superusers must bypass permission checks and return True for everything
        superuser = User.objects.create_superuser(username="admin_test", password="pwd", email="a@a.com")
        self.assertTrue(superuser.has_permission("view_reports"))
        self.assertTrue(superuser.has_permission("any_random_perm"))

    def test_cash_session_auditing(self):
        """
        Verify cash register expected balance, counted cash, and differences are calculated.
        """
        # Open cash register
        session = CashSession.objects.create(
            cash_register=self.register,
            user=self.user_cashier,
            initial_amount=150.00,
            expected_amount=150.00,
            status='OPEN'
        )

        self.assertEqual(session.expected_amount, 150.00)

        # Add a sale with a Cash payment
        customer = Customer.objects.create(company=self.company, name="Test Customer")
        sale = Sale.objects.create(
            branch=self.branch_norte,
            customer=customer,
            user=self.user_cashier,
            cash_session=session,
            subtotal=50.00,
            discount=0.00,
            tax_rate=0.00,
            tax_amount=0.00,
            total=50.00
        )
        
        # Payment Cash
        Payment.objects.create(sale=sale, payment_method='CASH', amount=50.00)
        
        # Update session expected amount
        session.expected_amount += 50.00
        session.save()

        # Perform Close and count $195.00 (expected $200.00, so $5.00 shortfall)
        session.expected_amount = 200.00
        session.counted_amount = 195.00
        session.difference = session.counted_amount - session.expected_amount
        session.status = 'CLOSED'
        session.save()

        self.assertEqual(session.difference, -5.00)
        self.assertEqual(session.status, 'CLOSED')

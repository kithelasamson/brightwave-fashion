from decimal import Decimal
import secrets

from app import create_app
from config import Config
from models import (
    db, Category, Supplier, Product, Inventory,
    Cart, CartItem
)
from services.checkout_service import (
    create_guest_order,
    normalize_kenyan_phone,
)


class TestConfig(Config):
    SECRET_KEY = "temporary-guest-checkout-test-key"
    SQLALCHEMY_DATABASE_URI = "sqlite://"
    TESTING = True
    WTF_CSRF_ENABLED = False


app = create_app(TestConfig)

with app.app_context():
    try:
        # This database exists only in memory.
        db.create_all()

        category = Category(
            name="Test Fashion",
            slug="test-fashion"
        )

        supplier = Supplier(
            business_name="Temporary Test Supplier",
            phone="+254712345678",
            town="Mombasa",
            county="Mombasa",
            country="Kenya",
            fulfilment_method="manual",
            can_dropship=True,
            is_active=True,
        )

        db.session.add_all([category, supplier])
        db.session.flush()

        product = Product(
            name="Temporary Test Shirt",
            slug="temporary-test-shirt",
            sku="BWF-TEST-001",
            description="Temporary product for checkout testing.",
            selling_price=Decimal("1500.00"),
            supplier_price=Decimal("900.00"),
            currency="KES",
            category_id=category.id,
            supplier_id=supplier.id,
            is_active=True,
        )

        db.session.add(product)
        db.session.flush()

        inventory = Inventory(
            product_id=product.id,
            supplier_id=supplier.id,
            supplier_stock=5,
            reserved_stock=0,
            reorder_level=1,
        )

        cart = Cart(
            user_id=None,
            session_token=secrets.token_urlsafe(32),
            status="active",
        )

        db.session.add_all([inventory, cart])
        db.session.flush()

        db.session.add(
            CartItem(
                cart_id=cart.id,
                product_id=product.id,
                quantity=1,
            )
        )

        db.session.commit()

        original_reserved = inventory.reserved_stock

        order = create_guest_order(
            cart,
            {
                "name": "Checkout Test Customer",
                "phone": "0712345678",
                "address": "Test delivery address",
                "town": "Mombasa",
                "county": "Mombasa",
                "notes": "Temporary checkout test",
            },
        )

        db.session.refresh(order)
        db.session.refresh(inventory)
        db.session.refresh(cart)

        assert order.user_id is None
        assert order.access_token
        assert len(order.items) == 1
        assert order.delivery is not None
        assert order.payment_status == "unpaid"
        assert order.total_amount == Decimal("1500.00")
        assert inventory.reserved_stock == original_reserved + 1
        assert cart.status == "converted"
        assert normalize_kenyan_phone("0712345678") == "+254712345678"

        print("\nGUEST CHECKOUT TEST PASSED")
        print("Order number:", order.order_number)
        print("Customer account required:", order.user_id is not None)
        print("Private tracking token created:", bool(order.access_token))
        print("Order items:", len(order.items))
        print("Delivery record created:", order.delivery is not None)
        print("Payment status:", order.payment_status)
        print("Order total: KSh", order.total_amount)
        print("Reserved stock:", inventory.reserved_stock)

    except Exception:
        db.session.rollback()
        raise

    finally:
        db.session.remove()
        db.drop_all()
        print("\nTemporary in-memory test database discarded.")

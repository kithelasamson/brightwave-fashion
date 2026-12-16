import secrets

from flask import session
from sqlalchemy import select

from models import db, Cart, CartItem, Product


CART_SESSION_KEY = "brightwave_cart_token"


def get_or_create_cart():
    """Retrieve or create the current visitor's shopping cart."""

    token = session.get(CART_SESSION_KEY)

    cart = None

    if token:
        cart = db.session.scalar(
            select(Cart).where(
                Cart.session_token == token,
                Cart.status == "active"
            )
        )

    if cart is None:
        token = secrets.token_urlsafe(32)

        cart = Cart(
            user_id=None,
            session_token=token,
            status="active"
        )

        db.session.add(cart)
        db.session.flush()

        session[CART_SESSION_KEY] = token
        session.permanent = True

    return cart


def get_cart_summary(cart):
    """Calculate cart quantities and subtotal from database prices."""

    items = list(cart.items)

    total_quantity = sum(item.quantity for item in items)

    subtotal = sum(
        (
            item.product.selling_price * item.quantity
            for item in items
        ),
        start=0
    )

    return {
        "items": items,
        "total_quantity": total_quantity,
        "subtotal": subtotal,
    }


def add_product_to_cart(product_id, quantity, selected_size=None,
                        selected_colour=None):
    """Add a valid product and variant to the current guest cart."""

    product = db.session.get(Product, product_id)

    if not product or not product.is_active:
        raise ValueError("This product is unavailable.")

    if not isinstance(quantity, int) or quantity < 1 or quantity > 20:
        raise ValueError("Quantity must be between 1 and 20.")

    inventory = product.inventory

    if inventory is None:
        raise ValueError("Stock information is unavailable.")

    existing_item = next(
        (
            item for item in get_or_create_cart().items
            if item.product_id == product.id
            and item.selected_size == selected_size
            and item.selected_colour == selected_colour
        ),
        None
    )

    current_quantity = existing_item.quantity if existing_item else 0

    if current_quantity + quantity > inventory.available_stock:
        raise ValueError(
            f"Only {inventory.available_stock} units are currently available."
        )

    cart = get_or_create_cart()

    if existing_item:
        existing_item.quantity += quantity
    else:
        db.session.add(
            CartItem(
                cart_id=cart.id,
                product_id=product.id,
                quantity=quantity,
                selected_size=selected_size,
                selected_colour=selected_colour
            )
        )

    db.session.commit()

    return cart


def update_cart_item(item_id, quantity):
    """Update a cart item quantity."""

    cart = get_or_create_cart()

    item = next(
        (item for item in cart.items if item.id == item_id),
        None
    )

    if item is None:
        raise ValueError("Cart item not found.")

    if not isinstance(quantity, int) or quantity < 1 or quantity > 20:
        raise ValueError("Quantity must be between 1 and 20.")

    inventory = item.product.inventory

    if inventory is None or quantity > inventory.available_stock:
        raise ValueError("Requested quantity exceeds available stock.")

    item.quantity = quantity
    db.session.commit()

    return cart


def remove_cart_item(item_id):
    """Remove a product from the current visitor's cart."""

    cart = get_or_create_cart()

    item = next(
        (item for item in cart.items if item.id == item_id),
        None
    )

    if item is None:
        raise ValueError("Cart item not found.")

    db.session.delete(item)
    db.session.commit()

    return cart

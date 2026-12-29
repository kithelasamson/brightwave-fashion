import secrets
import re
from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import select

from models import db, Cart, Order, OrderItem, Delivery


def normalize_kenyan_phone(phone):
    phone = re.sub(r"[\s\-()]", "", phone or "")

    if phone.startswith("+"):
        phone = phone[1:]

    if phone.startswith("0") and len(phone) == 10:
        phone = "254" + phone[1:]

    if phone.startswith("7") or phone.startswith("1"):
        if len(phone) == 9:
            phone = "254" + phone

    if not re.fullmatch(r"254[71]\d{8}", phone):
        raise ValueError(
            "Enter a valid Kenyan mobile number, e.g. 0712345678."
        )

    return "+" + phone


def create_guest_order(cart, customer, user_id=None):
    """Create an order from a guest cart in one database transaction."""

    if not cart or cart.status != "active":
        raise ValueError("Your shopping cart is no longer active.")

    if not cart.items:
        raise ValueError("Your shopping cart is empty.")

    name = customer.get("name", "").strip()
    phone = normalize_kenyan_phone(customer.get("phone", ""))
    address = customer.get("address", "").strip()
    town = customer.get("town", "").strip()
    county = customer.get("county", "").strip()
    notes = customer.get("notes", "").strip()

    if not name or len(name) > 150:
        raise ValueError("Enter your name (maximum 150 characters).")

    if not address or len(address) > 255:
        raise ValueError("Enter a valid delivery address.")

    if not town or len(town) > 100:
        raise ValueError("Enter a valid town.")

    if not county or len(county) > 100:
        raise ValueError("Enter a valid county.")

    if len(notes) > 2000:
        raise ValueError("Delivery notes are too long.")

    subtotal = Decimal("0.00")
    order_items = []

    try:
        # Recheck stock and prices immediately before order creation.
        for cart_item in list(cart.items):
            product = cart_item.product

            if not product or not product.is_active:
                raise ValueError(
                    "A product in your cart is no longer available."
                )

            inventory = product.inventory

            if inventory is None:
                raise ValueError(
                    f"Stock information is unavailable for {product.name}."
                )

            inventory = db.session.scalar(
                select(type(inventory))
                .where(type(inventory).id == inventory.id)
                .with_for_update()
            )

            if inventory is None:
                raise ValueError(
                    f"Stock information is unavailable for {product.name}."
                )

            available = inventory.available_stock

            if cart_item.quantity > available:
                raise ValueError(
                    f"Only {available} units of {product.name} are available."
                )

            if cart_item.quantity < 1:
                raise ValueError("Invalid product quantity.")

            price = Decimal(str(product.selling_price))
            supplier_cost = Decimal(str(product.supplier_price))

            if price < 0 or supplier_cost < 0:
                raise ValueError("Invalid product pricing.")

            subtotal += price * cart_item.quantity

            order_items.append({
                "product": product,
                "inventory": inventory,
                "quantity": cart_item.quantity,
                "price": price,
                "supplier_cost": supplier_cost,
                "size": cart_item.selected_size,
                "colour": cart_item.selected_colour,
            })

        delivery_fee = Decimal("0.00")
        discount = Decimal("0.00")
        total = subtotal + delivery_fee - discount

        order_number = (
            "BWF-" +
            datetime.now(timezone.utc).strftime("%Y%m%d") +
            "-" +
            secrets.token_hex(4).upper()
        )

        access_token = secrets.token_urlsafe(32)

        order = Order(
            order_number=order_number,
            user_id=user_id,
            access_token=access_token,
            status="pending",
            payment_status="unpaid",
            subtotal=subtotal,
            delivery_fee=delivery_fee,
            discount=discount,
            total_amount=total,
            currency="KES",
            shipping_name=name,
            shipping_phone=phone,
            shipping_address=address,
            shipping_town=town,
            shipping_county=county,
            customer_notes=notes or None,
        )

        db.session.add(order)
        db.session.flush()

        for entry in order_items:
            product = entry["product"]
            inventory = entry["inventory"]

            db.session.add(
                OrderItem(
                    order_id=order.id,
                    product_id=product.id,
                    supplier_id=product.supplier_id,
                    product_name=product.name,
                    product_sku=product.sku,
                    quantity=entry["quantity"],
                    unit_price=entry["price"],
                    supplier_cost=entry["supplier_cost"],
                    selected_size=entry["size"],
                    selected_colour=entry["colour"],
                )
            )

            inventory.reserved_stock += entry["quantity"]

        db.session.add(
            Delivery(
                order_id=order.id,
                delivery_status="awaiting_fulfilment",
            )
        )

        cart.status = "converted"

        db.session.commit()

        return order

    except Exception:
        db.session.rollback()
        raise

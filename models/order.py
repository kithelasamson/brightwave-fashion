from datetime import datetime, timezone

from models import db


class Order(db.Model):

    __tablename__ = "orders"

    id = db.Column(db.Integer, primary_key=True)

    order_number = db.Column(
        db.String(40),
        unique=True,
        nullable=False,
        index=True
    )

    # Optional for guest checkout.
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=True
    )

    # Private token used to access a guest order.
    access_token = db.Column(
        db.String(64),
        unique=True,
        nullable=True,
        index=True
    )

    status = db.Column(
        db.String(30),
        default="pending",
        nullable=False
    )

    payment_status = db.Column(
        db.String(30),
        default="unpaid",
        nullable=False
    )

    subtotal = db.Column(
        db.Numeric(12, 2),
        nullable=False
    )

    delivery_fee = db.Column(
        db.Numeric(12, 2),
        default=0,
        nullable=False
    )

    discount = db.Column(
        db.Numeric(12, 2),
        default=0,
        nullable=False
    )

    total_amount = db.Column(
        db.Numeric(12, 2),
        nullable=False
    )

    currency = db.Column(
        db.String(3),
        default="KES",
        nullable=False
    )

    shipping_name = db.Column(
        db.String(150),
        nullable=False
    )

    shipping_phone = db.Column(
        db.String(25),
        nullable=False
    )

    shipping_address = db.Column(
        db.String(255),
        nullable=False
    )

    shipping_town = db.Column(
        db.String(100),
        nullable=False
    )

    shipping_county = db.Column(
        db.String(100),
        nullable=False
    )

    customer_notes = db.Column(
        db.Text,
        nullable=True
    )

    created_at = db.Column(
        db.DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    updated_at = db.Column(
        db.DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    # Set once when supplier stock is deducted at dispatch.
    inventory_deducted_at = db.Column(
        db.DateTime(timezone=True),
        nullable=True,
    )

    user = db.relationship(
        "User",
        back_populates="orders"
    )

    items = db.relationship(
        "OrderItem",
        back_populates="order",
        cascade="all, delete-orphan"
    )

    payments = db.relationship(
        "Payment",
        back_populates="order"
    )

    delivery = db.relationship(
        "Delivery",
        back_populates="order",
        uselist=False,
        cascade="all, delete-orphan"
    )

    supplier_fulfilments = db.relationship(
        "SupplierFulfilment",
        back_populates="order",
        cascade="all, delete-orphan",
        order_by="SupplierFulfilment.id",
    )

    __table_args__ = (
        db.CheckConstraint(
            "subtotal >= 0 AND delivery_fee >= 0 "
            "AND discount >= 0 AND total_amount >= 0",
            name="ck_order_nonnegative_amounts"
        ),
    )

    def __repr__(self):
        return f"<Order {self.order_number}>"


class OrderItem(db.Model):

    __tablename__ = "order_items"

    id = db.Column(db.Integer, primary_key=True)

    order_id = db.Column(
        db.Integer,
        db.ForeignKey("orders.id"),
        nullable=False
    )

    product_id = db.Column(
        db.Integer,
        db.ForeignKey("products.id"),
        nullable=False
    )

    supplier_id = db.Column(
        db.Integer,
        db.ForeignKey("suppliers.id"),
        nullable=False
    )

    product_name = db.Column(
        db.String(180),
        nullable=False
    )

    product_sku = db.Column(
        db.String(80),
        nullable=False
    )

    quantity = db.Column(
        db.Integer,
        nullable=False
    )

    unit_price = db.Column(
        db.Numeric(12, 2),
        nullable=False
    )

    supplier_cost = db.Column(
        db.Numeric(12, 2),
        nullable=False
    )

    selected_size = db.Column(
        db.String(50),
        nullable=True
    )

    selected_colour = db.Column(
        db.String(50),
        nullable=True
    )

    order = db.relationship(
        "Order",
        back_populates="items"
    )

    product = db.relationship(
        "Product",
        back_populates="order_items"
    )

    supplier = db.relationship(
        "Supplier"
    )

    __table_args__ = (
        db.CheckConstraint(
            "quantity > 0",
            name="ck_order_item_positive_quantity"
        ),
    )

    @property
    def line_total(self):
        return self.quantity * self.unit_price

    def __repr__(self):
        return f"<OrderItem {self.product_name}>"


from datetime import datetime, timezone

from models import db


class Cart(db.Model):

    __tablename__ = "carts"

    id = db.Column(db.Integer, primary_key=True)

    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=False
    )

    status = db.Column(
        db.String(20),
        default="active",
        nullable=False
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

    user = db.relationship(
        "User",
        back_populates="carts"
    )

    items = db.relationship(
        "CartItem",
        back_populates="cart",
        cascade="all, delete-orphan"
    )

    def __repr__(self):

        return f"<Cart {self.id}>"


class CartItem(db.Model):

    __tablename__ = "cart_items"

    id = db.Column(db.Integer, primary_key=True)

    cart_id = db.Column(
        db.Integer,
        db.ForeignKey("carts.id"),
        nullable=False
    )

    product_id = db.Column(
        db.Integer,
        db.ForeignKey("products.id"),
        nullable=False
    )

    quantity = db.Column(
        db.Integer,
        default=1,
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

    cart = db.relationship(
        "Cart",
        back_populates="items"
    )

    product = db.relationship(
        "Product",
        back_populates="cart_items"
    )

    __table_args__ = (
        db.UniqueConstraint(
            "cart_id",
            "product_id",
            "selected_size",
            "selected_colour",
            name="uq_cart_product_variant"
        ),
        db.CheckConstraint(
            "quantity > 0",
            name="ck_cart_item_positive_quantity"
        ),
    )

    def __repr__(self):

        return f"<CartItem {self.product_id}>"

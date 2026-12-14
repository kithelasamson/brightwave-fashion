
from datetime import datetime, timezone
from decimal import Decimal

from models import db


class Product(db.Model):

    __tablename__ = "products"

    id = db.Column(db.Integer, primary_key=True)

    name = db.Column(
        db.String(180),
        nullable=False,
        index=True
    )

    slug = db.Column(
        db.String(200),
        unique=True,
        nullable=False
    )

    sku = db.Column(
        db.String(80),
        unique=True,
        nullable=False
    )

    description = db.Column(
        db.Text,
        nullable=True
    )

    selling_price = db.Column(
        db.Numeric(12, 2),
        nullable=False
    )

    supplier_price = db.Column(
        db.Numeric(12, 2),
        nullable=False
    )

    currency = db.Column(
        db.String(3),
        default="KES",
        nullable=False
    )

    category_id = db.Column(
        db.Integer,
        db.ForeignKey("categories.id"),
        nullable=False
    )

    supplier_id = db.Column(
        db.Integer,
        db.ForeignKey("suppliers.id"),
        nullable=False
    )

    image_url = db.Column(
        db.String(500),
        nullable=True
    )

    additional_images = db.Column(
        db.JSON,
        nullable=True
    )

    available_sizes = db.Column(
        db.JSON,
        nullable=True
    )

    available_colours = db.Column(
        db.JSON,
        nullable=True
    )

    is_active = db.Column(
        db.Boolean,
        default=True,
        nullable=False
    )

    is_featured = db.Column(
        db.Boolean,
        default=False,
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

    category = db.relationship(
        "Category",
        back_populates="products"
    )

    supplier = db.relationship(
        "Supplier",
        back_populates="products"
    )

    inventory = db.relationship(
        "Inventory",
        back_populates="product",
        uselist=False,
        cascade="all, delete-orphan"
    )

    order_items = db.relationship(
        "OrderItem",
        back_populates="product"
    )

    cart_items = db.relationship(
        "CartItem",
        back_populates="product"
    )

    reviews = db.relationship(
        "Review",
        back_populates="product"
    )

    def __repr__(self):

        return f"<Product {self.name}>"

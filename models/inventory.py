
from datetime import datetime, timezone

from models import db


class Inventory(db.Model):

    __tablename__ = "inventory"

    id = db.Column(db.Integer, primary_key=True)

    product_id = db.Column(
        db.Integer,
        db.ForeignKey("products.id"),
        unique=True,
        nullable=False
    )

    supplier_id = db.Column(
        db.Integer,
        db.ForeignKey("suppliers.id"),
        nullable=False
    )

    supplier_stock = db.Column(
        db.Integer,
        default=0,
        nullable=False
    )

    reserved_stock = db.Column(
        db.Integer,
        default=0,
        nullable=False
    )

    reorder_level = db.Column(
        db.Integer,
        default=2,
        nullable=False
    )

    last_verified_at = db.Column(
        db.DateTime(timezone=True),
        nullable=True
    )

    updated_at = db.Column(
        db.DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    product = db.relationship(
        "Product",
        back_populates="inventory"
    )

    supplier = db.relationship(
        "Supplier",
        back_populates="inventory"
    )

    @property
    def available_stock(self):

        return max(
            0,
            self.supplier_stock - self.reserved_stock
        )

    @property
    def is_low_stock(self):

        return self.available_stock <= self.reorder_level

    def __repr__(self):

        return f"<Inventory Product={self.product_id}>"


from datetime import datetime, timezone

from models import db


class Supplier(db.Model):

    __tablename__ = "suppliers"

    id = db.Column(db.Integer, primary_key=True)

    business_name = db.Column(
        db.String(150),
        nullable=False
    )

    contact_person = db.Column(
        db.String(120),
        nullable=True
    )

    email = db.Column(
        db.String(150),
        nullable=True
    )

    phone = db.Column(
        db.String(25),
        nullable=False,
        index=True
    )

    address = db.Column(
        db.String(255),
        nullable=True
    )

    town = db.Column(
        db.String(100),
        nullable=True
    )

    county = db.Column(
        db.String(100),
        nullable=True
    )

    country = db.Column(
        db.String(100),
        default="Kenya",
        nullable=False
    )

    fulfilment_method = db.Column(
        db.String(30),
        default="manual",
        nullable=False
    )

    can_dropship = db.Column(
        db.Boolean,
        default=False,
        nullable=False
    )

    is_verified = db.Column(
        db.Boolean,
        default=False,
        nullable=False
    )

    is_active = db.Column(
        db.Boolean,
        default=True,
        nullable=False
    )

    notes = db.Column(
        db.Text,
        nullable=True
    )

    created_at = db.Column(
        db.DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    products = db.relationship(
        "Product",
        back_populates="supplier"
    )

    inventory = db.relationship(
        "Inventory",
        back_populates="supplier"
    )

    fulfilments = db.relationship(
        "SupplierFulfilment",
        back_populates="supplier",
    )

    def __repr__(self):

        return f"<Supplier {self.business_name}>"

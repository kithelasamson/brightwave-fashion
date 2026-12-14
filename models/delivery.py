
from datetime import datetime, timezone

from models import db


class Delivery(db.Model):

    __tablename__ = "deliveries"

    id = db.Column(db.Integer, primary_key=True)

    order_id = db.Column(
        db.Integer,
        db.ForeignKey("orders.id"),
        unique=True,
        nullable=False
    )

    delivery_provider = db.Column(
        db.String(120),
        nullable=True
    )

    tracking_number = db.Column(
        db.String(120),
        nullable=True
    )

    delivery_status = db.Column(
        db.String(30),
        default="awaiting_fulfilment",
        nullable=False
    )

    dispatch_date = db.Column(
        db.DateTime(timezone=True),
        nullable=True
    )

    estimated_delivery_date = db.Column(
        db.DateTime(timezone=True),
        nullable=True
    )

    delivered_at = db.Column(
        db.DateTime(timezone=True),
        nullable=True
    )

    delivery_notes = db.Column(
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

    order = db.relationship(
        "Order",
        back_populates="delivery"
    )

    def __repr__(self):

        return f"<Delivery Order={self.order_id}>"

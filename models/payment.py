
from datetime import datetime, timezone

from models import db


class Payment(db.Model):

    __tablename__ = "payments"

    id = db.Column(db.Integer, primary_key=True)

    order_id = db.Column(
        db.Integer,
        db.ForeignKey("orders.id"),
        nullable=False,
        index=True
    )

    payment_reference = db.Column(
        db.String(100),
        unique=True,
        nullable=False
    )

    payment_method = db.Column(
        db.String(30),
        nullable=False
    )

    provider = db.Column(
        db.String(50),
        nullable=False
    )

    amount = db.Column(
        db.Numeric(12, 2),
        nullable=False
    )

    currency = db.Column(
        db.String(3),
        default="KES",
        nullable=False
    )

    status = db.Column(
        db.String(30),
        default="pending",
        nullable=False
    )

    checkout_request_id = db.Column(
        db.String(150),
        unique=True,
        nullable=True
    )

    merchant_request_id = db.Column(
        db.String(150),
        nullable=True
    )

    transaction_code = db.Column(
        db.String(100),
        unique=True,
        nullable=True
    )

    phone_number = db.Column(
        db.String(25),
        nullable=True
    )

    provider_metadata = db.Column(
        db.JSON,
        nullable=True
    )

    paid_at = db.Column(
        db.DateTime(timezone=True),
        nullable=True
    )

    created_at = db.Column(
        db.DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    order = db.relationship(
        "Order",
        back_populates="payments"
    )

    __table_args__ = (
        db.CheckConstraint(
            "amount >= 0",
            name="ck_payment_nonnegative_amount"
        ),
    )

    def __repr__(self):

        return f"<Payment {self.payment_reference}>"

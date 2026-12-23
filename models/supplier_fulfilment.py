from datetime import datetime, timezone

from models import db


def utcnow():
    return datetime.now(timezone.utc)


class SupplierFulfilment(db.Model):
    __tablename__ = "supplier_fulfilments"

    id = db.Column(db.Integer, primary_key=True)

    order_id = db.Column(
        db.Integer,
        db.ForeignKey("orders.id"),
        nullable=False,
        index=True,
    )

    supplier_id = db.Column(
        db.Integer,
        db.ForeignKey("suppliers.id"),
        nullable=False,
        index=True,
    )

    status = db.Column(
        db.String(30),
        nullable=False,
        default="requested",
        index=True,
    )

    supplier_reference = db.Column(db.String(120), nullable=True)
    delivery_provider = db.Column(db.String(120), nullable=True)
    tracking_number = db.Column(db.String(120), nullable=True)
    notes = db.Column(db.Text, nullable=True)

    requested_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=utcnow,
    )
    acknowledged_at = db.Column(db.DateTime(timezone=True), nullable=True)
    prepared_at = db.Column(db.DateTime(timezone=True), nullable=True)
    dispatched_at = db.Column(db.DateTime(timezone=True), nullable=True)
    received_at = db.Column(db.DateTime(timezone=True), nullable=True)

    inventory_deducted_at = db.Column(
        db.DateTime(timezone=True),
        nullable=True,
    )

    order = db.relationship(
        "Order",
        back_populates="supplier_fulfilments",
    )

    supplier = db.relationship(
        "Supplier",
        back_populates="fulfilments",
    )

    __table_args__ = (
        db.UniqueConstraint(
            "order_id",
            "supplier_id",
            name="uq_supplier_fulfilment_order_supplier",
        ),
        db.CheckConstraint(
            "status IN ('requested', 'acknowledged', 'preparing', "
            "'dispatched', 'received')",
            name="ck_supplier_fulfilment_status",
        ),
    )

    def __repr__(self):
        return (
            f"<SupplierFulfilment order={self.order_id} "
            f"supplier={self.supplier_id} status={self.status}>"
        )


from datetime import datetime, timezone

from models import db


class Review(db.Model):

    __tablename__ = "reviews"

    id = db.Column(db.Integer, primary_key=True)

    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=False
    )

    product_id = db.Column(
        db.Integer,
        db.ForeignKey("products.id"),
        nullable=False
    )

    rating = db.Column(
        db.Integer,
        nullable=False
    )

    comment = db.Column(
        db.Text,
        nullable=True
    )

    is_verified_purchase = db.Column(
        db.Boolean,
        default=False,
        nullable=False
    )

    is_approved = db.Column(
        db.Boolean,
        default=False,
        nullable=False
    )

    created_at = db.Column(
        db.DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    user = db.relationship(
        "User",
        back_populates="reviews"
    )

    product = db.relationship(
        "Product",
        back_populates="reviews"
    )

    __table_args__ = (
        db.CheckConstraint(
            "rating >= 1 AND rating <= 5",
            name="ck_review_rating_range"
        ),
        db.UniqueConstraint(
            "user_id",
            "product_id",
            name="uq_user_product_review"
        ),
    )

    def __repr__(self):

        return f"<Review Product={self.product_id}>"

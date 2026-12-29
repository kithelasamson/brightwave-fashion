from datetime import datetime, timezone

from werkzeug.security import generate_password_hash, check_password_hash

from models import db


def utc_now():
    return datetime.now(timezone.utc)


class User(db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)

    first_name = db.Column(db.String(80), nullable=False)
    last_name = db.Column(db.String(80), nullable=False)

    # Customers may register with email, phone, or both.
    email = db.Column(
        db.String(150),
        unique=True,
        nullable=True,
        index=True,
    )

    phone = db.Column(
        db.String(20),
        unique=True,
        nullable=True,
        index=True,
    )

    password_hash = db.Column(db.String(255), nullable=False)

    is_active = db.Column(db.Boolean, default=True, nullable=False)

    email_verified = db.Column(
        db.Boolean,
        default=False,
        nullable=False,
    )

    created_at = db.Column(
        db.DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )

    updated_at = db.Column(
        db.DateTime(timezone=True),
        default=utc_now,
        onupdate=utc_now,
        nullable=False,
    )

    carts = db.relationship(
        "Cart",
        back_populates="user",
        cascade="all, delete-orphan",
    )

    orders = db.relationship(
        "Order",
        back_populates="user",
    )

    reviews = db.relationship(
        "Review",
        back_populates="user",
        cascade="all, delete-orphan",
    )

    __table_args__ = (
        db.CheckConstraint(
            "email IS NOT NULL OR phone IS NOT NULL",
            name="ck_users_at_least_one_contact",
        ),
    )

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    @property
    def full_name(self):
        return f"{self.first_name} {self.last_name}"

    def __repr__(self):
        return f"<User {self.email or self.phone or self.id}>"

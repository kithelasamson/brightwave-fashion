from urllib.parse import urlsplit

from flask import (
    Blueprint, render_template, request, redirect,
    url_for, flash, session, g
)
from sqlalchemy import or_
from sqlalchemy.exc import IntegrityError
from email_validator import validate_email, EmailNotValidError

from models import db, User, Order
from services.checkout_service import normalize_kenyan_phone
from services.decorators import customer_required

customer_bp = Blueprint("customer", __name__, url_prefix="/account")


def safe_next_url(value):
    if not value:
        return None
    parsed = urlsplit(value)
    if parsed.scheme or parsed.netloc or not value.startswith("/") or value.startswith("//"):
        return None
    return value


@customer_bp.route("/register", methods=["GET", "POST"])
def register():
    if session.get("customer_user_id"):
        return redirect(url_for("customer.dashboard"))

    if request.method == "POST":
        first_name = request.form.get("first_name", "").strip()
        last_name = request.form.get("last_name", "").strip()
        email_input = request.form.get("email", "").strip()
        phone_input = request.form.get("phone", "").strip()
        password = request.form.get("password", "")
        confirmation = request.form.get("confirm_password", "")

        try:
            if not first_name or len(first_name) > 80:
                raise ValueError("Enter a first name of up to 80 characters.")
            if not last_name or len(last_name) > 80:
                raise ValueError("Enter a last name of up to 80 characters.")
            if not email_input and not phone_input:
                raise ValueError("Provide an email address or phone number.")
            if len(password) < 10:
                raise ValueError("Your password must contain at least 10 characters.")
            if password != confirmation:
                raise ValueError("The passwords do not match.")

            email = None
            phone = None

            if email_input:
                email = validate_email(
                    email_input,
                    check_deliverability=False,
                ).normalized.lower()

            if phone_input:
                phone = normalize_kenyan_phone(phone_input)

            conditions = []
            if email:
                conditions.append(User.email == email)
            if phone:
                conditions.append(User.phone == phone)

            if db.session.query(User.id).filter(or_(*conditions)).first():
                raise ValueError("An account already exists with that email or phone number.")

            customer = User(
                first_name=first_name,
                last_name=last_name,
                email=email,
                phone=phone,
            )
            customer.set_password(password)
            db.session.add(customer)
            db.session.commit()

            session["customer_user_id"] = customer.id
            session.permanent = True
            flash("Your BrightWave Fashion account has been created.", "success")
            return redirect(url_for("customer.dashboard"))

        except (ValueError, EmailNotValidError) as error:
            db.session.rollback()
            flash(str(error), "error")
        except IntegrityError:
            db.session.rollback()
            flash("An account already exists with those details.", "error")

    return render_template("customer/register.html")


@customer_bp.route("/login", methods=["GET", "POST"])
def login():
    if session.get("customer_user_id"):
        return redirect(url_for("customer.dashboard"))

    destination = safe_next_url(request.args.get("next"))

    if request.method == "POST":
        identifier = request.form.get("identifier", "").strip()
        password = request.form.get("password", "")
        destination = safe_next_url(request.form.get("next"))

        try:
            if not identifier or not password:
                raise ValueError("Enter your email or phone number and password.")

            if "@" in identifier:
                customer = User.query.filter_by(
                    email=identifier.lower()
                ).first()
            else:
                phone = normalize_kenyan_phone(identifier)
                customer = User.query.filter_by(phone=phone).first()

            if not customer or not customer.is_active or not customer.check_password(password):
                raise ValueError("The login details are incorrect.")

            session["customer_user_id"] = customer.id
            session.permanent = True
            flash("Welcome back to BrightWave Fashion.", "success")
            return redirect(destination or url_for("customer.dashboard"))

        except ValueError as error:
            flash(str(error), "error")

    return render_template("customer/login.html", next_url=destination or "")


@customer_bp.route("/logout", methods=["POST"])
@customer_required
def logout():
    session.pop("customer_user_id", None)
    flash("You have been logged out.", "success")
    return redirect(url_for("main.home"))


@customer_bp.route("/")
@customer_required
def dashboard():
    customer = g.current_customer
    orders = (
        Order.query
        .filter_by(user_id=customer.id)
        .order_by(Order.created_at.desc())
        .all()
    )
    return render_template(
        "customer/dashboard.html",
        customer=customer,
        orders=orders,
    )

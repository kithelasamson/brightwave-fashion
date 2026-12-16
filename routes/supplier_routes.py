import re

from flask import (
    Blueprint,
    flash,
    redirect,
    render_template,
    request,
    url_for,
)
from sqlalchemy import or_
from sqlalchemy.exc import IntegrityError

from models import db, Supplier
from services.decorators import admin_required


supplier_bp = Blueprint(
    "suppliers",
    __name__,
    url_prefix="/admin/suppliers"
)

ALLOWED_FULFILMENT_METHODS = {
    "manual",
    "supplier_delivery",
    "third_party_courier",
    "integrated",
}


def process_supplier_form(supplier=None):
    """Validate and apply supplier form details."""

    business_name = request.form.get("business_name", "").strip()
    contact_person = request.form.get("contact_person", "").strip()
    email = request.form.get("email", "").strip().lower()
    phone = request.form.get("phone", "").strip()
    address = request.form.get("address", "").strip()
    town = request.form.get("town", "").strip()
    county = request.form.get("county", "").strip()
    country = request.form.get("country", "Kenya").strip()
    fulfilment_method = request.form.get(
        "fulfilment_method", "manual"
    ).strip()
    notes = request.form.get("notes", "").strip()

    if not business_name or not phone:
        raise ValueError("Business name and phone number are required.")

    if len(business_name) > 150:
        raise ValueError("Business name must not exceed 150 characters.")

    if len(contact_person) > 120:
        raise ValueError("Contact person must not exceed 120 characters.")

    if email:
        if len(email) > 150 or not re.fullmatch(
            r"[^@\s]+@[^@\s]+\.[^@\s]+", email
        ):
            raise ValueError("Enter a valid supplier email address.")

    if not re.fullmatch(r"[0-9+\s().-]{7,25}", phone):
        raise ValueError("Enter a valid supplier phone number.")

    if len(address) > 255:
        raise ValueError("Address must not exceed 255 characters.")

    if len(town) > 100 or len(county) > 100 or len(country) > 100:
        raise ValueError("Town, county or country is too long.")

    if not country:
        raise ValueError("Country is required.")

    if fulfilment_method not in ALLOWED_FULFILMENT_METHODS:
        raise ValueError("Select a valid fulfilment method.")

    if supplier is None:
        supplier = Supplier()

    supplier.business_name = business_name
    supplier.contact_person = contact_person or None
    supplier.email = email or None
    supplier.phone = phone
    supplier.address = address or None
    supplier.town = town or None
    supplier.county = county or None
    supplier.country = country
    supplier.fulfilment_method = fulfilment_method
    supplier.can_dropship = request.form.get("can_dropship") == "on"
    supplier.notes = notes or None

    db.session.add(supplier)
    return supplier


@supplier_bp.route("/")
@admin_required
def index():
    """Display and search registered suppliers."""

    search = request.args.get("q", "").strip()
    query = Supplier.query

    if search:
        term = f"%{search}%"
        query = query.filter(
            or_(
                Supplier.business_name.ilike(term),
                Supplier.contact_person.ilike(term),
                Supplier.phone.ilike(term),
                Supplier.email.ilike(term),
                Supplier.town.ilike(term),
                Supplier.county.ilike(term),
            )
        )

    suppliers = query.order_by(
        Supplier.created_at.desc()
    ).all()

    return render_template(
        "admin/suppliers.html",
        suppliers=suppliers,
        search=search,
    )


@supplier_bp.route("/new", methods=["GET", "POST"])
@admin_required
def new():
    """Register a supplier."""

    if request.method == "POST":
        try:
            supplier = process_supplier_form()
            db.session.commit()

            flash("Supplier registered successfully.", "success")
            return redirect(url_for("suppliers.index"))

        except ValueError as error:
            db.session.rollback()
            flash(str(error), "danger")

        except IntegrityError:
            db.session.rollback()
            flash(
                "The supplier could not be saved because of conflicting data.",
                "danger",
            )

    return render_template("admin/supplier_form.html", supplier=None)


@supplier_bp.route("/<int:supplier_id>/edit", methods=["GET", "POST"])
@admin_required
def edit(supplier_id):
    """Edit an existing supplier."""

    supplier = db.get_or_404(Supplier, supplier_id)

    if request.method == "POST":
        try:
            process_supplier_form(supplier)
            db.session.commit()

            flash("Supplier details updated successfully.", "success")
            return redirect(url_for("suppliers.index"))

        except ValueError as error:
            db.session.rollback()
            flash(str(error), "danger")

        except IntegrityError:
            db.session.rollback()
            flash(
                "The supplier could not be updated because of conflicting data.",
                "danger",
            )

    return render_template(
        "admin/supplier_form.html",
        supplier=supplier,
    )


@supplier_bp.route("/<int:supplier_id>/toggle", methods=["POST"])
@admin_required
def toggle(supplier_id):
    """Activate or deactivate a supplier."""

    supplier = db.get_or_404(Supplier, supplier_id)
    supplier.is_active = not supplier.is_active

    db.session.commit()

    message = (
        "Supplier activated."
        if supplier.is_active
        else "Supplier deactivated."
    )
    flash(message, "success")

    return redirect(url_for("suppliers.index"))


@supplier_bp.route("/<int:supplier_id>/verify", methods=["POST"])
@admin_required
def verify(supplier_id):
    """Toggle supplier verification status."""

    supplier = db.get_or_404(Supplier, supplier_id)
    supplier.is_verified = not supplier.is_verified

    db.session.commit()

    message = (
        "Supplier verified."
        if supplier.is_verified
        else "Supplier verification removed."
    )
    flash(message, "success")

    return redirect(url_for("suppliers.index"))

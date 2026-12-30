
import re
import uuid
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path

from flask import (
    Blueprint,
    current_app,
    flash,
    g,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from sqlalchemy.exc import IntegrityError
from werkzeug.utils import secure_filename

from models import (
    db,
    Admin,
    Product,
    Category,
    Supplier,
    Inventory,
    Order,
    Delivery,
    Payment,
    SupplierFulfilment,
)
from services.decorators import admin_required


admin_bp = Blueprint("admin", __name__, url_prefix="/admin")

ALLOWED_IMAGE_EXTENSIONS = {"jpg", "jpeg", "png", "webp"}
MAX_IMAGE_SIZE = 5 * 1024 * 1024


def parse_list(value):
    """Convert comma-separated values into a unique list."""
    return list(dict.fromkeys(
        item.strip()
        for item in (value or "").split(",")
        if item.strip()
    ))


def create_unique_slug(name, product_id=None):
    """Generate a unique URL-friendly product slug."""
    base_slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    base_slug = base_slug[:180] or "product"
    slug = base_slug
    counter = 2

    while True:
        query = Product.query.filter_by(slug=slug)

        if product_id is not None:
            query = query.filter(Product.id != product_id)

        if query.first() is None:
            return slug

        suffix = f"-{counter}"
        slug = f"{base_slug[:200 - len(suffix)]}{suffix}"
        counter += 1


def save_product_image(image):
    """Validate and save a product image."""
    original_name = secure_filename(image.filename or "")
    extension = original_name.rsplit(".", 1)[-1].lower() if "." in original_name else ""

    if extension not in ALLOWED_IMAGE_EXTENSIONS:
        raise ValueError("Use a JPG, JPEG, PNG or WebP product image.")

    image.stream.seek(0, 2)
    size = image.stream.tell()
    image.stream.seek(0)

    if size == 0 or size > MAX_IMAGE_SIZE:
        raise ValueError("The image must be between 1 byte and 5 MB.")

    header = image.stream.read(12)
    image.stream.seek(0)

    is_jpeg = header.startswith(b"\xff\xd8\xff")
    is_png = header.startswith(b"\x89PNG\r\n\x1a\n")
    is_webp = (
        len(header) >= 12
        and header[:4] == b"RIFF"
        and header[8:12] == b"WEBP"
    )

    if not (is_jpeg or is_png or is_webp):
        raise ValueError("The uploaded file is not a valid supported image.")

    if extension in {"jpg", "jpeg"} and not is_jpeg:
        raise ValueError("The image extension does not match its file type.")
    if extension == "png" and not is_png:
        raise ValueError("The image extension does not match its file type.")
    if extension == "webp" and not is_webp:
        raise ValueError("The image extension does not match its file type.")

    filename = f"{uuid.uuid4().hex}.{extension}"
    upload_folder = Path(current_app.static_folder) / "uploads" / "products"
    upload_folder.mkdir(parents=True, exist_ok=True)

    image.save(upload_folder / filename)

    return f"uploads/products/{filename}"


def remove_product_image(image_url):
    """Remove only files inside the product upload directory."""
    if not image_url:
        return

    upload_folder = (
        Path(current_app.static_folder) / "uploads" / "products"
    ).resolve()

    image_path = (Path(current_app.static_folder) / image_url).resolve()

    try:
        image_path.relative_to(upload_folder)
    except ValueError:
        return

    if image_path.is_file():
        image_path.unlink()


def process_product_form(product=None):
    """Validate submitted product details and prepare the product record."""
    name = request.form.get("name", "").strip()
    sku = request.form.get("sku", "").strip().upper()
    description = request.form.get("description", "").strip()

    if not name or not sku:
        raise ValueError("Product name and SKU are required.")

    if len(name) > 180 or len(sku) > 80:
        raise ValueError("Product name or SKU is too long.")

    try:
        selling_price = Decimal(
            request.form.get("selling_price", "").strip()
        )
        supplier_price = Decimal(
            request.form.get("supplier_price", "").strip()
        )
    except InvalidOperation:
        raise ValueError("Enter valid product prices.")

    if (
        not selling_price.is_finite()
        or not supplier_price.is_finite()
        or selling_price <= 0
        or supplier_price < 0
    ):
        raise ValueError(
            "Selling price must be positive and supplier price cannot be negative."
        )

    if (
        selling_price.as_tuple().exponent < -2
        or supplier_price.as_tuple().exponent < -2
        or selling_price >= Decimal("10000000000")
        or supplier_price >= Decimal("10000000000")
    ):
        raise ValueError(
            "Prices must have at most two decimal places and fit the supported range."
        )

    category_id = request.form.get("category_id", type=int)
    supplier_id = request.form.get("supplier_id", type=int)

    category = db.session.get(Category, category_id) if category_id else None
    supplier = db.session.get(Supplier, supplier_id) if supplier_id else None

    if not category or not category.is_active:
        raise ValueError("Select an active product category.")

    if not supplier or not supplier.is_active:
        raise ValueError("Select an active supplier.")

    duplicate_sku = Product.query.filter_by(sku=sku)

    if product:
        duplicate_sku = duplicate_sku.filter(Product.id != product.id)

    if duplicate_sku.first():
        raise ValueError("This product SKU already exists.")

    stock_text = request.form.get("supplier_stock", "0").strip()
    reorder_text = request.form.get("reorder_level", "2").strip()

    try:
        stock = int(stock_text)
        reorder_level = int(reorder_text)
    except ValueError:
        raise ValueError("Stock and reorder level must be whole numbers.")

    if not 0 <= stock <= 1000000:
        raise ValueError("Supplier stock must be between 0 and 1,000,000.")

    if not 0 <= reorder_level <= 1000000:
        raise ValueError("Reorder level must be between 0 and 1,000,000.")

    image = request.files.get("image")
    new_image_url = None

    if image and image.filename:
        new_image_url = save_product_image(image)

    if product is None:
        product = Product()

    old_image_url = product.image_url

    product.name = name
    product.slug = create_unique_slug(name, product.id)
    product.sku = sku
    product.description = description
    product.selling_price = selling_price
    product.supplier_price = supplier_price
    product.currency = "KES"
    product.category = category
    product.supplier = supplier
    product.available_sizes = parse_list(
        request.form.get("available_sizes", "")
    )
    product.available_colours = parse_list(
        request.form.get("available_colours", "")
    )
    product.is_active = request.form.get("is_active") == "on"
    product.is_featured = request.form.get("is_featured") == "on"

    if new_image_url:
        product.image_url = new_image_url

    if product.inventory:
        inventory = product.inventory
        inventory.supplier = supplier
        inventory.supplier_stock = stock
        inventory.reorder_level = reorder_level
        inventory.last_verified_at = datetime.now(timezone.utc)
    else:
        product.inventory = Inventory(
            supplier=supplier,
            supplier_stock=stock,
            reserved_stock=0,
            reorder_level=reorder_level,
            last_verified_at=datetime.now(timezone.utc),
        )

    db.session.add(product)
    db.session.flush()

    return product, old_image_url if new_image_url else None


@admin_bp.route("/login", methods=["GET", "POST"])
def login():
    """Authenticate an administrator."""
    if session.get("admin_id"):
        return redirect(url_for("admin.dashboard"))

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        admin = Admin.query.filter_by(email=email).first()

        if (
            admin
            and admin.is_active
            and admin.role == "admin"
            and admin.check_password(password)
        ):
            session.clear()
            session["admin_id"] = admin.id
            session.permanent = True

            admin.last_login = datetime.now(timezone.utc)
            db.session.commit()

            flash("Welcome back to BrightWave Fashion.", "success")
            return redirect(url_for("admin.dashboard"))

        flash("Invalid email or password, or this account is inactive.", "danger")

    return render_template("admin/login.html")


@admin_bp.route("/logout", methods=["POST"])
@admin_required
def logout():
    """End the administrator session."""
    session.clear()
    flash("You have been logged out.", "success")
    return redirect(url_for("admin.login"))


@admin_bp.route("/dashboard")
@admin_required
def dashboard():
    """Display the administration overview."""
    return render_template(
        "admin/dashboard.html",
        admin=g.current_admin,
        total_products=Product.query.count(),
        active_products=Product.query.filter_by(is_active=True).count(),
        total_categories=Category.query.count(),
        total_suppliers=Supplier.query.count(),
        low_stock_count=Inventory.query.filter(
            Inventory.supplier_stock - Inventory.reserved_stock
            <= Inventory.reorder_level
        ).count(),
        recent_products=Product.query.order_by(
            Product.created_at.desc()
        ).limit(5).all(),
    )


@admin_bp.route("/products")
@admin_required
def products():
    """List and search products."""
    search = request.args.get("q", "").strip()

    query = Product.query

    if search:
        query = query.filter(
            db.or_(
                Product.name.ilike(f"%{search}%"),
                Product.sku.ilike(f"%{search}%"),
            )
        )

    product_list = query.order_by(Product.created_at.desc()).all()

    return render_template(
        "admin/products.html",
        products=product_list,
        search=search,
    )


@admin_bp.route("/products/new", methods=["GET", "POST"])
@admin_required
def new_product():
    """Create a product and its inventory record."""
    if request.method == "POST":
        try:
            product, old_image_url = process_product_form()
            db.session.commit()

            flash("Product created successfully.", "success")
            return redirect(url_for("admin.products"))

        except ValueError as error:
            db.session.rollback()
            flash(str(error), "danger")

        except IntegrityError:
            db.session.rollback()
            flash("A product with those details already exists.", "danger")

    return render_template(
        "admin/product_form.html",
        product=None,
        categories=Category.query.filter_by(is_active=True).order_by(
            Category.name
        ).all(),
        suppliers=Supplier.query.filter_by(is_active=True).order_by(
            Supplier.business_name
        ).all(),
    )


@admin_bp.route(
    "/products/<int:product_id>/edit",
    methods=["GET", "POST"]
)
@admin_required
def edit_product(product_id):
    """Edit an existing product and its inventory."""
    product = db.get_or_404(Product, product_id)

    if request.method == "POST":
        try:
            product, old_image_url = process_product_form(product)
            db.session.commit()

            if old_image_url:
                remove_product_image(old_image_url)

            flash("Product updated successfully.", "success")
            return redirect(url_for("admin.products"))

        except ValueError as error:
            db.session.rollback()
            flash(str(error), "danger")

        except IntegrityError:
            db.session.rollback()
            flash("A product with those details already exists.", "danger")

    return render_template(
        "admin/product_form.html",
        product=product,
        categories=Category.query.filter(
            Category.is_active.is_(True)
            | (Category.id == product.category_id)
        ).order_by(Category.name).all(),
        suppliers=Supplier.query.filter(
            Supplier.is_active.is_(True)
            | (Supplier.id == product.supplier_id)
        ).order_by(Supplier.business_name).all(),
    )


@admin_bp.route(
    "/products/<int:product_id>/toggle",
    methods=["POST"]
)
@admin_required
def toggle_product(product_id):
    """Activate or deactivate a product."""
    product = db.get_or_404(Product, product_id)
    product.is_active = not product.is_active

    db.session.commit()

    flash(
        "Product activated." if product.is_active else "Product deactivated.",
        "success",
    )
    return redirect(url_for("admin.products"))


@admin_bp.route(
    "/products/<int:product_id>/delete",
    methods=["POST"]
)
@admin_required
def delete_product(product_id):
    """Archive a product instead of permanently deleting its records."""
    product = db.get_or_404(Product, product_id)
    product.is_active = False

    db.session.commit()

    flash("Product archived successfully.", "success")
    return redirect(url_for("admin.products"))


# ---------------- ADMIN ORDER MANAGEMENT ----------------

from services.inventory_service import release_order_reservations
from services.supplier_fulfilment_service import (
    deduct_supplier_fulfilment_inventory,
)

ORDER_STATUSES = {"pending", "processing", "fulfilled", "settled", "cancelled"}
EDITABLE_ORDER_STATUSES = {"pending", "processing", "cancelled"}
DELIVERY_STATUSES = {
    "awaiting_fulfilment", "processing", "dispatched",
    "in_transit", "delivered", "failed",
}


@admin_bp.route("/orders")
@admin_required
def orders():
    search = request.args.get("q", "").strip()[:120]
    status_filter = request.args.get("status", "").strip()
    payment_filter = request.args.get("payment", "").strip()

    query = Order.query

    if search:
        term = f"%{search}%"
        query = query.filter(db.or_(
            Order.order_number.ilike(term),
            Order.shipping_name.ilike(term),
            Order.shipping_phone.ilike(term),
            Order.shipping_town.ilike(term),
        ))

    if status_filter in ORDER_STATUSES:
        query = query.filter(Order.status == status_filter)

    if payment_filter in {"unpaid", "paid"}:
        query = query.filter(Order.payment_status == payment_filter)
    elif payment_filter in {"pending", "failed", "cancelled", "reversed"}:
        query = query.join(Payment).filter(
            Payment.status == payment_filter
        ).distinct()

    results = query.order_by(Order.created_at.desc()).limit(200).all()

    return render_template(
        "admin/orders.html",
        orders=results,
        search=search,
        status_filter=status_filter,
        payment_filter=payment_filter,
        order_statuses=sorted(ORDER_STATUSES),
        editable_order_statuses=sorted(EDITABLE_ORDER_STATUSES),
    )


@admin_bp.route("/orders/<int:order_id>")
@admin_required
def order_detail(order_id):
    order = db.get_or_404(Order, order_id)
    return render_template(
        "admin/order_detail.html",
        order=order,
        order_statuses=sorted(ORDER_STATUSES),
        editable_order_statuses=sorted(EDITABLE_ORDER_STATUSES),
        delivery_statuses=sorted(DELIVERY_STATUSES),
    )


@admin_bp.route("/orders/<int:order_id>/status", methods=["POST"])
@admin_required
def update_order_status(order_id):
    order = db.get_or_404(Order, order_id)
    new_status = request.form.get("status", "").strip()

    if new_status not in EDITABLE_ORDER_STATUSES:
        flash("Invalid order status.", "danger")

    elif new_status == "cancelled":
        if order.status == "cancelled":
            flash(
                "This order is already cancelled. Stock was not changed again.",
                "info",
            )

        elif order.payment_status == "paid":
            flash(
                "A paid order cannot be cancelled without a verified refund process.",
                "danger",
            )

        elif any(payment.status == "pending" for payment in order.payments):
            flash(
                "This order has a pending M-Pesa request. Confirm its final result "
                "before cancelling it.",
                "danger",
            )

        elif any(
            row.inventory_deducted_at is not None
            or row.status in {"dispatched", "received"}
            for row in order.supplier_fulfilments
        ):
            flash(
                "This order cannot be cancelled because a supplier has "
                "already dispatched or supplied stock.",
                "danger",
            )

        elif order.delivery and (
            order.delivery.dispatch_date is not None
            or order.delivery.delivery_status
            in {"dispatched", "in_transit", "delivered", "failed"}
        ):
            flash(
                "This order cannot be cancelled after dispatch has started.",
                "danger",
            )

        else:
            try:
                released_units = release_order_reservations(order)
                order.status = "cancelled"

                if order.delivery:
                    note = (
                        "Order cancelled by administrator; "
                        "reserved stock released."
                    )
                    previous = (order.delivery.delivery_notes or "").strip()
                    order.delivery.delivery_notes = (
                        f"{previous}\n{note}" if previous else note
                    )[:2000]

                db.session.commit()

                flash(
                    f"Order cancelled. {released_units} reserved unit(s) "
                    "returned to available stock. Payment records were not changed.",
                    "success",
                )

            except ValueError as exc:
                db.session.rollback()
                flash(str(exc), "danger")

            except Exception:
                db.session.rollback()
                flash(
                    "Cancellation could not be completed. "
                    "No stock changes were saved.",
                    "danger",
                )

    elif new_status == "processing" and order.payment_status != "paid":
        flash(
            "An order can enter processing only after verified payment.",
            "danger",
        )

    elif new_status == "pending" and order.status != "pending":
        flash(
            "An order cannot be moved backwards to pending.",
            "danger",
        )

    elif order.status in {"fulfilled", "settled"}:
        flash(
            "Completed orders cannot be changed through this status form.",
            "danger",
        )

    elif order.status == "cancelled" and new_status != "cancelled":
        flash("Cancelled orders cannot be reopened here.", "danger")

    else:
        order.status = new_status
        db.session.commit()
        flash(
            "Order status updated. Payment status was not changed.",
            "success",
        )

    return redirect(url_for("admin.order_detail", order_id=order.id))

@admin_bp.route(
    "/orders/<int:order_id>/supplier-fulfilments",
    methods=["POST"],
)
@admin_required
def create_supplier_fulfilments(order_id):
    order = db.get_or_404(Order, order_id)

    if order.status == "cancelled":
        flash("Cancelled orders cannot receive supplier requests.", "danger")
        return redirect(url_for("admin.order_detail", order_id=order.id))

    if order.payment_status != "paid":
        flash(
            "Supplier requests can only be created after payment is verified.",
            "danger",
        )
        return redirect(url_for("admin.order_detail", order_id=order.id))

    supplier_ids = sorted({
        item.supplier_id
        for item in order.items
    })

    if not supplier_ids:
        flash("This order has no items to fulfil.", "danger")
        return redirect(url_for("admin.order_detail", order_id=order.id))

    existing_ids = {
        row.supplier_id
        for row in SupplierFulfilment.query.filter_by(
            order_id=order.id
        ).all()
    }

    missing_ids = [
        supplier_id
        for supplier_id in supplier_ids
        if supplier_id not in existing_ids
    ]

    if not missing_ids:
        flash(
            "Supplier fulfilment requests already exist. "
            "No duplicate requests were created.",
            "info",
        )
        return redirect(url_for("admin.order_detail", order_id=order.id))

    try:
        for supplier_id in missing_ids:
            db.session.add(
                SupplierFulfilment(
                    order_id=order.id,
                    supplier_id=supplier_id,
                    status="requested",
                )
            )

        db.session.commit()
        flash(
            f"Created {len(missing_ids)} supplier fulfilment request(s). "
            "Contact each supplier using the details shown below.",
            "success",
        )

    except Exception:
        db.session.rollback()
        flash(
            "Supplier requests could not be created. "
            "No partial changes were saved.",
            "danger",
        )

    return redirect(url_for("admin.order_detail", order_id=order.id))


@admin_bp.route(
    "/supplier-fulfilments/<int:fulfilment_id>",
    methods=["POST"],
)
@admin_required
def update_supplier_fulfilment(fulfilment_id):
    fulfilment = db.get_or_404(SupplierFulfilment, fulfilment_id)
    order = fulfilment.order

    new_status = request.form.get("status", "").strip()

    transitions = {
        "requested": "acknowledged",
        "acknowledged": "preparing",
        "preparing": "dispatched",
        "dispatched": "received",
        "received": None,
    }

    if new_status not in transitions and new_status != fulfilment.status:
        flash("Invalid supplier fulfilment status.", "danger")
        return redirect(url_for("admin.order_detail", order_id=order.id))

    if new_status != fulfilment.status:
        expected = transitions.get(fulfilment.status)

        if new_status != expected:
            flash(
                "Supplier fulfilment must follow this sequence: "
                "Requested → Acknowledged → Preparing → Dispatched → Received.",
                "danger",
            )
            return redirect(
                url_for("admin.order_detail", order_id=order.id)
            )

    if order.status == "cancelled":
        flash("Cancelled orders cannot be fulfilled.", "danger")
        return redirect(url_for("admin.order_detail", order_id=order.id))

    now = datetime.now(timezone.utc)

    try:
        if new_status == "dispatched":
            if order.payment_status != "paid":
                raise ValueError(
                    "Dispatch is blocked until payment is verified."
                )

            deducted_units = deduct_supplier_fulfilment_inventory(fulfilment)
            fulfilment.dispatched_at = now

        else:
            deducted_units = 0

        fulfilment.status = new_status

        if new_status == "acknowledged" and not fulfilment.acknowledged_at:
            fulfilment.acknowledged_at = now

        if new_status == "preparing" and not fulfilment.prepared_at:
            fulfilment.prepared_at = now

        if new_status == "received" and not fulfilment.received_at:
            fulfilment.received_at = now

        fulfilment.supplier_reference = (
            request.form.get("supplier_reference", "").strip()[:120] or None
        )
        fulfilment.delivery_provider = (
            request.form.get("delivery_provider", "").strip()[:120] or None
        )
        fulfilment.tracking_number = (
            request.form.get("tracking_number", "").strip()[:120] or None
        )
        fulfilment.notes = (
            request.form.get("notes", "").strip()[:2000] or None
        )

        db.session.commit()

        if deducted_units:
            flash(
                f"Supplier dispatch recorded. {deducted_units} unit(s) "
                "deducted from this supplier's stock and reservations.",
                "success",
            )
        else:
            flash("Supplier fulfilment updated successfully.", "success")

    except ValueError as exc:
        db.session.rollback()
        flash(str(exc), "danger")

    except Exception:
        db.session.rollback()
        flash(
            "Supplier fulfilment could not be updated. "
            "No changes were saved.",
            "danger",
        )

    return redirect(url_for("admin.order_detail", order_id=order.id))


@admin_bp.route("/orders/<int:order_id>/delivery", methods=["POST"])
@admin_required
def update_delivery_status(order_id):
    order = db.get_or_404(Order, order_id)
    delivery = order.delivery
    new_status = request.form.get("delivery_status", "").strip()

    allowed_delivery_transitions = {
        "awaiting_fulfilment": {"processing", "failed"},
        "processing": {"dispatched", "failed"},
        "dispatched": {"in_transit", "failed"},
        "in_transit": {"delivered", "failed"},
        "failed": set(),
        "delivered": set(),
    }

    if not delivery:
        flash("No delivery record exists for this order.", "danger")
    elif new_status not in DELIVERY_STATUSES:
        flash("Invalid delivery status.", "danger")
    elif order.status in {"cancelled", "fulfilled", "settled"}:
        flash("Cancelled or completed orders cannot be changed.", "danger")
    elif (
        new_status != delivery.delivery_status
        and new_status not in allowed_delivery_transitions.get(
            delivery.delivery_status, set()
        )
    ):
        flash(
            "Invalid delivery progression. Follow: "
            "Awaiting fulfilment → Processing → Dispatched → "
            "In transit → Delivered. Failed deliveries cannot be "
            "reopened through this form.",
            "danger",
        )
    elif (
        new_status in {"processing", "dispatched", "in_transit", "delivered"}
        and order.payment_status != "paid"
    ):
        flash(
            "Only orders with verified payment can be dispatched or delivered.",
            "danger",
        )
    elif (
        new_status in {"processing", "dispatched", "in_transit", "delivered"}
        and (
            not order.supplier_fulfilments
            or any(
                row.status != "received"
                for row in order.supplier_fulfilments
            )
        )
    ):
        flash(
            "Every supplier consignment must be received and recorded "
            "before customer delivery can advance.",
            "danger",
        )
    elif delivery.delivery_status == "delivered" and new_status != "delivered":
        flash("Delivered orders cannot be moved backwards here.", "danger")
    else:
        now = datetime.now(timezone.utc)
        delivery.delivery_status = new_status
        delivery.delivery_provider = (
            request.form.get("delivery_provider", "").strip()[:120] or None
        )
        delivery.tracking_number = (
            request.form.get("tracking_number", "").strip()[:120] or None
        )
        delivery.delivery_notes = (
            request.form.get("delivery_notes", "").strip()[:2000] or None
        )

        if new_status in {"dispatched", "in_transit"} and not delivery.dispatch_date:
            delivery.dispatch_date = now

        if new_status == "delivered" and not delivery.delivered_at:
            delivery.delivered_at = now

        if new_status == "delivered":
            order.status = "settled"
        elif new_status in {"processing", "dispatched", "in_transit"}:
            if order.status == "pending":
                order.status = "processing"

        db.session.commit()
        flash("Customer delivery information updated successfully.", "success")

    return redirect(url_for("admin.order_detail", order_id=order.id))

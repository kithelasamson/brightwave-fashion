
from flask import render_template, jsonify, current_app

from routes import main


@main.route("/")
def home():
    return render_template("index.html")


@main.route("/health")
def health():
    return jsonify({
        "status": "healthy",
        "application": "BrightWave Fashion"
    }), 200


@main.route("/about")
def about():
    return render_template("about.html")


# ============================================================
# BRIGHTWAVE FASHION - GUEST SHOPPING CART
# ============================================================

from flask import request, redirect, url_for, flash
from models import db, Product
from services.cart_service import (
    get_or_create_cart,
    get_cart_summary,
    add_product_to_cart,
    update_cart_item,
    remove_cart_item,
)


@main.route("/cart")
def cart():
    shopping_cart = get_or_create_cart()
    summary = get_cart_summary(shopping_cart)

    return render_template(
        "cart.html",
        cart=shopping_cart,
        items=summary["items"],
        total_quantity=summary["total_quantity"],
        subtotal=summary["subtotal"],
    )


@main.route("/cart/add/<int:product_id>", methods=["POST"])
def add_to_cart(product_id):
    try:
        quantity = int(request.form.get("quantity", 1))
        selected_size = request.form.get("selected_size", "").strip() or None
        selected_colour = request.form.get("selected_colour", "").strip() or None

        product = db.session.get(Product, product_id)

        if product is None or not product.is_active:
            raise ValueError("This product is unavailable.")

        if product.available_sizes and selected_size not in product.available_sizes:
            raise ValueError("Please select a valid size.")

        if product.available_colours and selected_colour not in product.available_colours:
            raise ValueError("Please select a valid colour.")

        add_product_to_cart(
            product_id=product_id,
            quantity=quantity,
            selected_size=selected_size,
            selected_colour=selected_colour,
        )

        flash(f"{product.name} was added to your shopping cart.", "success")

    except (ValueError, TypeError) as error:
        db.session.rollback()
        flash(str(error), "error")

    return redirect(url_for("main.cart"))


@main.route("/cart/update/<int:item_id>", methods=["POST"])
def update_cart(item_id):
    try:
        quantity = int(request.form.get("quantity", 1))
        update_cart_item(item_id, quantity)
        flash("Your cart has been updated.", "success")

    except (ValueError, TypeError) as error:
        db.session.rollback()
        flash(str(error), "error")

    return redirect(url_for("main.cart"))


@main.route("/cart/remove/<int:item_id>", methods=["POST"])
def remove_from_cart(item_id):
    try:
        remove_cart_item(item_id)
        flash("Product removed from your cart.", "success")

    except ValueError as error:
        db.session.rollback()
        flash(str(error), "error")

    return redirect(url_for("main.cart"))


# ============================================================
# BRIGHTWAVE FASHION - CUSTOMER PRODUCT CATALOGUE
# ============================================================

@main.route("/shop")
def shop():
    from models import Category

    search_term = request.args.get("q", "").strip()
    category_id = request.args.get("category", "").strip()

    query = Product.query.filter_by(is_active=True)

    if search_term:
        query = query.filter(
            Product.name.ilike(f"%{search_term}%")
        )

    if category_id:
        try:
            query = query.filter(Product.category_id == int(category_id))
        except ValueError:
            category_id = ""

    products = query.order_by(
        Product.is_featured.desc(),
        Product.created_at.desc()
    ).all()

    categories = Category.query.filter_by(
        is_active=True
    ).order_by(Category.name.asc()).all()

    return render_template(
        "shop.html",
        products=products,
        categories=categories,
        search_term=search_term,
        selected_category=category_id,
    )


# ============================================================
# BRIGHTWAVE FASHION - GUEST CHECKOUT AND ORDER TRACKING
# ============================================================

from services.checkout_service import create_guest_order


@main.route("/checkout", methods=["GET", "POST"])
def checkout():
    from flask import session

    shopping_cart = get_or_create_cart()
    summary = get_cart_summary(shopping_cart)

    if not summary["items"]:
        flash("Your shopping cart is empty.", "error")
        return redirect(url_for("main.cart"))

    if request.method == "POST":
        customer = {
            "name": request.form.get("name", ""),
            "phone": request.form.get("phone", ""),
            "address": request.form.get("address", ""),
            "town": request.form.get("town", ""),
            "county": request.form.get("county", ""),
            "notes": request.form.get("notes", ""),
        }

        try:
            from models import User

            customer_id = session.get("customer_user_id")
            account_customer = (
                db.session.get(User, customer_id) if customer_id else None
            )
            if account_customer is not None and not account_customer.is_active:
                session.pop("customer_user_id", None)
                account_customer = None

            order = create_guest_order(
                shopping_cart,
                customer,
                user_id=account_customer.id if account_customer else None,
            )

            # Remove the converted cart token from the visitor session.
            session.pop("brightwave_cart_token", None)

            return redirect(
                url_for(
                    "main.order_tracking",
                    order_number=order.order_number,
                    access_token=order.access_token,
                )
            )

        except ValueError as error:
            db.session.rollback()
            flash(str(error), "error")

        except Exception:
            db.session.rollback()
            current_app.logger.exception("Guest checkout failed.")
            flash(
                "We could not complete your order. Please try again.",
                "error"
            )

    return render_template(
        "checkout.html",
        items=summary["items"],
        total_quantity=summary["total_quantity"],
        subtotal=summary["subtotal"],
    )


@main.route(
    "/orders/<string:order_number>/<string:access_token>",
    methods=["GET"]
)
def order_tracking(order_number, access_token):
    from models import Order

    order = Order.query.filter_by(
        order_number=order_number,
        access_token=access_token,
    ).first_or_404()

    return render_template("order_tracking.html", order=order)

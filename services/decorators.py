from functools import wraps
from flask import session, redirect, url_for, flash, g, request
from models import Admin, User


def admin_required(view_function):
    @wraps(view_function)
    def wrapped_view(*args, **kwargs):
        admin_id = session.get("admin_id")
        if not admin_id:
            flash("Please log in to access the administration area.", "warning")
            return redirect(url_for("admin.login"))

        admin = Admin.query.get(admin_id)
        if admin is None or not admin.is_active or admin.role != "admin":
            session.clear()
            flash("Your administrator session is invalid. Please log in again.", "warning")
            return redirect(url_for("admin.login"))

        g.current_admin = admin
        return view_function(*args, **kwargs)
    return wrapped_view


def customer_required(view_function):
    @wraps(view_function)
    def wrapped_view(*args, **kwargs):
        customer_id = session.get("customer_user_id")
        customer = User.query.filter_by(
            id=customer_id,
            is_active=True,
        ).first() if customer_id else None

        if customer is None:
            session.pop("customer_user_id", None)
            flash("Please log in to view your customer account.", "warning")
            return redirect(url_for(
                "customer.login",
                next=request.full_path.rstrip("?"),
            ))

        g.current_customer = customer
        return view_function(*args, **kwargs)
    return wrapped_view


from functools import wraps

from flask import (
    session,
    redirect,
    url_for,
    flash,
    g,
)

from models import Admin


def admin_required(view_function):
    """Restrict access to authenticated, active administrators."""

    @wraps(view_function)
    def wrapped_view(*args, **kwargs):

        admin_id = session.get("admin_id")

        if not admin_id:
            flash(
                "Please log in to access the administration area.",
                "warning"
            )
            return redirect(url_for("admin.login"))

        admin = Admin.query.get(admin_id)

        if (
            admin is None
            or not admin.is_active
            or admin.role != "admin"
        ):
            session.clear()

            flash(
                "Your administrator session is invalid. Please log in again.",
                "warning"
            )

            return redirect(url_for("admin.login"))

        g.current_admin = admin

        return view_function(*args, **kwargs)

    return wrapped_view

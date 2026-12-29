from flask import Blueprint

main = Blueprint("main", __name__)

from routes import main_routes
from routes.admin_routes import admin_bp
from routes.supplier_routes import supplier_bp
from routes.payment_routes import payment_bp
from routes.customer_routes import customer_bp

__all__ = ["main", "admin_bp", "supplier_bp", "payment_bp", "customer_bp"]

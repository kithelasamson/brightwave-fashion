
from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate
from flask_wtf.csrf import CSRFProtect


# Shared application extensions

db = SQLAlchemy()

migrate = Migrate()

csrf = CSRFProtect()


# Import every model for SQLAlchemy metadata registration.

from models.user import User
from models.admin import Admin
from models.category import Category
from models.supplier import Supplier
from models.product import Product
from models.inventory import Inventory
from models.cart import Cart, CartItem
from models.order import Order, OrderItem
from models.payment import Payment
from models.delivery import Delivery
from models.supplier_fulfilment import SupplierFulfilment
from models.review import Review


__all__ = [
    "db",
    "migrate",
    "csrf",
    "User",
    "Admin",
    "Category",
    "Supplier",
    "Product",
    "Inventory",
    "Cart",
    "CartItem",
    "Order",
    "OrderItem",
    "Payment",
    "Delivery",
    "SupplierFulfilment",
    "Review",
]

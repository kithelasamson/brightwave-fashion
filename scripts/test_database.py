from sqlalchemy import text

from app import app
from models import (
    db, User, Admin, Category, Supplier, Product, Inventory,
    Cart, CartItem, Order, OrderItem, Payment, Delivery, Review
)


def test_database():
    with app.app_context():
        print("=" * 55)
        print("BRIGHTWAVE FASHION DATABASE TEST")
        print("=" * 55)

        db.session.execute(text("SELECT 1"))
        print("[OK] Database connection successful.")

        tables = sorted(db.metadata.tables.keys())

        print(f"\nRegistered database tables: {len(tables)}")

        for table in tables:
            print(f"[OK] {table}")

        print("\nMODEL TESTS")

        model_classes = [
            User, Admin, Category, Supplier, Product, Inventory,
            Cart, CartItem, Order, OrderItem, Payment, Delivery, Review
        ]

        for model in model_classes:
            count = db.session.query(model).count()
            print(f"[OK] {model.__name__}: {count} records")

        print("\nCATEGORY TESTS")

        for category in Category.query.order_by(Category.name).all():
            print(f"[OK] {category.name}: {category.slug}")

        print("\nALL DATABASE TESTS COMPLETED.")


if __name__ == "__main__":
    test_database()

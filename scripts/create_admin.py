import getpass

from app import app
from models import db, Admin


def main():
    print("\nBrightWave Fashion - Create Administrator\n")

    full_name = input("Administrator full name: ").strip()
    email = input("Administrator email: ").strip().lower()

    if not full_name or not email:
        print("Name and email are required.")
        return

    if len(full_name) > 120 or len(email) > 150 or "@" not in email:
        print("Please enter valid name and email details.")
        return

    password = getpass.getpass("Password (minimum 12 characters): ")
    confirm_password = getpass.getpass("Confirm password: ")

    if len(password) < 12:
        print("Password must contain at least 12 characters.")
        return

    if password != confirm_password:
        print("Passwords do not match.")
        return

    with app.app_context():
        existing_admin = Admin.query.filter(
            db.func.lower(Admin.email) == email
        ).first()

        if existing_admin:
            print("An administrator with this email already exists.")
            return

        admin = Admin(
            full_name=full_name,
            email=email,
            role="admin",
            is_active=True,
        )
        admin.set_password(password)

        db.session.add(admin)

        try:
            db.session.commit()
        except Exception:
            db.session.rollback()
            raise

        print("\nAdministrator account created successfully.")
        print(f"Email: {email}")


if __name__ == "__main__":
    main()


import os
from datetime import timedelta
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
INSTANCE_DIR = BASE_DIR / "instance"

INSTANCE_DIR.mkdir(parents=True, exist_ok=True)

load_dotenv(BASE_DIR / ".env")


class Config:
    SECRET_KEY = os.getenv("SECRET_KEY")

    if not SECRET_KEY:
        raise RuntimeError(
            "SECRET_KEY is missing. Configure it in your .env file."
        )

    SQLALCHEMY_DATABASE_URI = os.getenv(
        "DATABASE_URL",
        "sqlite:///brightwave.db"
    )

    # Support modern PostgreSQL connections through psycopg 3.
    if SQLALCHEMY_DATABASE_URI.startswith("postgres://"):
        SQLALCHEMY_DATABASE_URI = (
            SQLALCHEMY_DATABASE_URI.replace(
                "postgres://",
                "postgresql+psycopg://",
                1
            )
        )

    elif SQLALCHEMY_DATABASE_URI.startswith("postgresql://"):
        SQLALCHEMY_DATABASE_URI = (
            SQLALCHEMY_DATABASE_URI.replace(
                "postgresql://",
                "postgresql+psycopg://",
                1
            )
        )

    SQLALCHEMY_TRACK_MODIFICATIONS = False

    SQLALCHEMY_ENGINE_OPTIONS = {
        "pool_pre_ping": True
    }

    WTF_CSRF_ENABLED = True

    WTF_CSRF_TIME_LIMIT = 3600

    SESSION_COOKIE_HTTPONLY = True

    SESSION_COOKIE_SAMESITE = "Lax"

    SESSION_COOKIE_SECURE = (
        os.getenv("COOKIE_SECURE", "0").lower()
        in ("1", "true", "yes")
    )

    PERMANENT_SESSION_LIFETIME = timedelta(minutes=30)

    MAX_CONTENT_LENGTH = 2 * 1024 * 1024

    DEBUG = (
        os.getenv("FLASK_DEBUG", "0").lower()
        in ("1", "true", "yes")
    )


    # Safaricom Daraja M-Pesa configuration.
    MPESA_ENVIRONMENT = os.getenv("MPESA_ENVIRONMENT", "sandbox").lower()

    if MPESA_ENVIRONMENT not in ("sandbox", "production"):
        raise RuntimeError("MPESA_ENVIRONMENT must be sandbox or production.")

    MPESA_BASE_URL = os.getenv(
        "MPESA_BASE_URL",
        "https://sandbox.safaricom.co.ke"
        if MPESA_ENVIRONMENT == "sandbox"
        else "https://api.safaricom.co.ke"
    ).rstrip("/")

    MPESA_CONSUMER_KEY = os.getenv("MPESA_CONSUMER_KEY", "")
    MPESA_CONSUMER_SECRET = os.getenv("MPESA_CONSUMER_SECRET", "")
    MPESA_SHORTCODE = os.getenv("MPESA_SHORTCODE", "")
    MPESA_PASSKEY = os.getenv("MPESA_PASSKEY", "")
    MPESA_CALLBACK_URL = os.getenv("MPESA_CALLBACK_URL", "")
    MPESA_TRANSACTION_TYPE = os.getenv(
        "MPESA_TRANSACTION_TYPE",
        "CustomerPayBillOnline"
    )

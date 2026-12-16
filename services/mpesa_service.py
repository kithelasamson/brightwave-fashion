import base64
import secrets
import threading
import time
from datetime import datetime

import requests
from flask import current_app

from models import db, Payment
from services.checkout_service import normalize_kenyan_phone


_token_cache = {}
_token_lock = threading.Lock()


def _get_access_token():
    """Get and temporarily cache a Daraja OAuth access token."""

    config = current_app.config
    key = config.get("MPESA_CONSUMER_KEY")
    secret = config.get("MPESA_CONSUMER_SECRET")

    if not key or not secret:
        raise RuntimeError(
            "Configure MPESA_CONSUMER_KEY and MPESA_CONSUMER_SECRET."
        )

    cache_key = (key, secret)
    now = time.monotonic()

    with _token_lock:
        cached = _token_cache.get(cache_key)

        if cached and cached["expires_at"] > now:
            return cached["token"]

        response = requests.get(
            f'{config["MPESA_BASE_URL"]}/oauth/v1/generate',
            params={"grant_type": "client_credentials"},
            auth=(key, secret),
            timeout=20,
        )
        response.raise_for_status()

        data = response.json()
        token = data.get("access_token")

        if not token:
            raise RuntimeError("Daraja did not return an access token.")

        try:
            expires_in = int(data.get("expires_in", 3600))
        except (TypeError, ValueError):
            expires_in = 3600

        _token_cache[cache_key] = {
            "token": token,
            "expires_at": now + max(60, expires_in - 60),
        }

        return token


def initiate_stk_push(order, phone):
    """Create a pending payment and request an M-Pesa STK Push."""

    config = current_app.config

    required = (
        "MPESA_CONSUMER_KEY",
        "MPESA_CONSUMER_SECRET",
        "MPESA_SHORTCODE",
        "MPESA_PASSKEY",
        "MPESA_CALLBACK_URL",
    )

    missing = [key for key in required if not config.get(key)]

    if missing:
        raise RuntimeError(
            "Missing Daraja configuration: " + ", ".join(missing)
        )

    callback_url = config["MPESA_CALLBACK_URL"].strip()

    if not callback_url.startswith("https://"):
        raise RuntimeError(
            "Daraja requires a publicly reachable HTTPS callback URL."
        )

    if not order or order.payment_status == "paid":
        raise ValueError("This order cannot accept another payment.")

    phone = normalize_kenyan_phone(phone)
    shortcode = str(config["MPESA_SHORTCODE"]).strip()

    amount_decimal = order.total_amount

    if amount_decimal != amount_decimal.to_integral_value():
        raise ValueError(
            "M-Pesa STK Push requires a whole-number KES amount. "
            "This order total contains cents."
        )

    amount = int(amount_decimal)

    if amount < 1:
        raise ValueError("The payment amount must be at least KSh 1.")

    timestamp = datetime.now().strftime("%Y%m%d%H%M%S")

    password = base64.b64encode(
        f'{shortcode}{config["MPESA_PASSKEY"]}{timestamp}'.encode()
    ).decode()

    payment = Payment(
        order_id=order.id,
        payment_reference="BWF-PAY-" + secrets.token_hex(12).upper(),
        payment_method="mpesa",
        provider="safaricom",
        amount=amount,
        currency="KES",
        status="pending",
        phone_number=phone,
        provider_metadata={
            "environment": config["MPESA_ENVIRONMENT"],
            "stage": "created",
        },
    )

    # Persist before contacting Safaricom.
    db.session.add(payment)
    db.session.commit()

    payload = {
        "BusinessShortCode": shortcode,
        "Password": password,
        "Timestamp": timestamp,
        "TransactionType": config["MPESA_TRANSACTION_TYPE"],
        "Amount": amount,
        "PartyA": phone.lstrip("+"),
        "PartyB": shortcode,
        "PhoneNumber": phone.lstrip("+"),
        "CallBackURL": callback_url,
        "AccountReference": order.order_number,
        "TransactionDesc": "BrightWave Fashion Order",
    }

    try:
        token = _get_access_token()

        response = requests.post(
            f'{config["MPESA_BASE_URL"]}/mpesa/stkpush/v1/processrequest',
            json=payload,
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json",
            },
            timeout=30,
        )

        response.raise_for_status()
        result = response.json()

    except requests.RequestException as error:
        # A timeout can occur after Safaricom has received the request.
        # Keep it pending until its outcome can be reconciled.
        payment.provider_metadata = {
            **(payment.provider_metadata or {}),
            "stage": "request_uncertain",
            "error": str(error)[:500],
        }
        db.session.commit()

        raise RuntimeError(
            "We could not confirm the STK Push response. "
            "Check the payment record before retrying."
        ) from error

    except (ValueError, RuntimeError):
        raise

    except Exception:
        db.session.rollback()
        raise

    if str(result.get("ResponseCode", "")) != "0":
        payment.status = "failed"
        payment.provider_metadata = {
            **(payment.provider_metadata or {}),
            "stage": "rejected",
            "response": result,
        }
        db.session.commit()

        raise RuntimeError(
            result.get("ResponseDescription")
            or result.get("errorMessage")
            or "Safaricom rejected the STK Push request."
        )

    payment.checkout_request_id = result.get("CheckoutRequestID")
    payment.merchant_request_id = result.get("MerchantRequestID")
    payment.provider_metadata = {
        **(payment.provider_metadata or {}),
        "stage": "stk_requested",
        "response_description": result.get("ResponseDescription"),
        "customer_message": result.get("CustomerMessage"),
    }

    db.session.commit()

    return payment

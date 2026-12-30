from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation

from flask import (
    Blueprint,
    current_app,
    flash,
    jsonify,
    redirect,
    request,
    url_for,
    abort,
)
from sqlalchemy import select

from models import db, csrf, Order, Payment
from services.checkout_service import normalize_kenyan_phone
from services.mpesa_service import initiate_stk_push, query_stk_push


payment_bp = Blueprint(
    "payments",
    __name__,
    url_prefix="/payments/mpesa",
)


def callback_response():
    return jsonify({
        "ResultCode": 0,
        "ResultDesc": "Accepted",
    }), 200


def tracking_redirect(order):
    return redirect(url_for(
        "main.order_tracking",
        order_number=order.order_number,
        access_token=order.access_token,
    ))


@payment_bp.route(
    "/orders/<string:order_number>/<string:access_token>/initiate",
    methods=["POST"],
)
def initiate_mpesa(order_number, access_token):
    order = db.session.scalar(
        select(Order).where(
            Order.order_number == order_number,
            Order.access_token == access_token,
        )
    )

    if order is None:
        abort(404)

    if order.status == "cancelled":
        flash("This order has been cancelled and cannot accept payment.", "danger")
        return tracking_redirect(order)

    if order.payment_status == "paid":
        flash("This order has already been paid.", "success")
        return tracking_redirect(order)

    pending = db.session.scalar(
        select(Payment)
        .where(
            Payment.order_id == order.id,
            Payment.status == "pending",
        )
        .order_by(Payment.id.desc())
    )

    if pending:
        flash(
            "A payment request is already pending. "
            "Check your phone or wait for its result.",
            "warning",
        )
        return tracking_redirect(order)

    try:
        payment = initiate_stk_push(order, order.shipping_phone)

        current_app.logger.info(
            "STK Push requested for order %s, payment %s",
            order.order_number,
            payment.payment_reference,
        )

        flash(
            "M-Pesa payment prompt requested. "
            "Enter your PIN if the prompt arrives. "
            "Your order will update after Safaricom confirms payment.",
            "success",
        )

    except (ValueError, RuntimeError) as error:
        db.session.rollback()
        flash(str(error), "error")

    except Exception:
        db.session.rollback()
        current_app.logger.exception(
            "Unable to initiate M-Pesa payment."
        )
        flash(
            "We could not start M-Pesa payment. Please try again later.",
            "error",
        )

    return tracking_redirect(order)


@payment_bp.route("/callback", methods=["POST"])
@csrf.exempt
def mpesa_callback():
    """
    Receive the Daraja callback and independently verify its result.

    Callback data alone is never sufficient to mark an order as paid.
    """
    payload = request.get_json(silent=True) or {}
    callback = (
        (payload.get("Body") or {}).get("stkCallback") or {}
    )

    checkout_id = callback.get("CheckoutRequestID")
    merchant_id = callback.get("MerchantRequestID")

    if not checkout_id:
        current_app.logger.warning(
            "M-Pesa callback missing CheckoutRequestID."
        )
        return callback_response()

    payment = db.session.scalar(
        select(Payment)
        .where(Payment.checkout_request_id == checkout_id)
        .with_for_update()
    )

    if payment is None:
        current_app.logger.warning(
            "Unmatched M-Pesa callback: %s",
            checkout_id,
        )
        return callback_response()

    if merchant_id != payment.merchant_request_id:
        current_app.logger.warning(
            "M-Pesa merchant request mismatch: %s",
            checkout_id,
        )
        return callback_response()

    if payment.status == "paid":
        return callback_response()

    try:
        callback_result_code = int(callback.get("ResultCode"))
    except (TypeError, ValueError):
        current_app.logger.warning(
            "Invalid M-Pesa callback result code: %s",
            checkout_id,
        )
        return callback_response()

    # Verify the transaction directly with Safaricom.
    try:
        query_result = query_stk_push(payment)
        query_result_code = int(query_result["ResultCode"])

    except (KeyError, TypeError, ValueError, RuntimeError):
        current_app.logger.warning(
            "Safaricom STK Query did not provide a final verifiable "
            "result for checkout %s. Payment remains pending.",
            checkout_id,
            exc_info=True,
        )
        return callback_response()

    except Exception:
        current_app.logger.exception(
            "Safaricom STK Query failed for checkout %s. "
            "Payment remains pending.",
            checkout_id,
        )
        return callback_response()

    # The callback and Safaricom's independent result must agree.
    if callback_result_code != query_result_code:
        current_app.logger.error(
            "M-Pesa callback/query result mismatch for %s. "
            "Payment remains pending.",
            checkout_id,
        )
        return callback_response()

    if query_result_code != 0:
        # Safaricom ResultCode 1032 specifically means the
        # customer cancelled the STK request.
        cancelled = query_result_code == 1032

        payment.status = "cancelled" if cancelled else "failed"
        payment.provider_metadata = {
            **(payment.provider_metadata or {}),
            "stage": (
                "safaricom_confirmed_cancelled"
                if cancelled
                else "safaricom_confirmed_failed"
            ),
            "callback_result_code": callback_result_code,
            "query_result_code": query_result_code,
            "query_result_description": str(
                query_result.get("ResultDesc", "")
            )[:500],
        }
        db.session.commit()
        return callback_response()

    # Only successful Safaricom Query results reach this section.
    items = (
        (callback.get("CallbackMetadata") or {}).get("Item") or []
    )

    metadata = {
        item.get("Name"): item.get("Value")
        for item in items
        if isinstance(item, dict) and item.get("Name")
    }

    receipt = metadata.get("MpesaReceiptNumber")

    try:
        received_amount = Decimal(str(metadata.get("Amount")))
        received_phone = normalize_kenyan_phone(
            str(metadata.get("PhoneNumber") or "")
        )
        expected_phone = normalize_kenyan_phone(
            payment.phone_number or ""
        )
    except (InvalidOperation, ValueError, TypeError):
        current_app.logger.error(
            "Invalid M-Pesa callback metadata for %s. "
            "Payment remains pending.",
            checkout_id,
        )
        return callback_response()

    if (
        not receipt
        or received_amount != Decimal(str(payment.amount))
        or received_phone != expected_phone
    ):
        current_app.logger.error(
            "M-Pesa callback metadata validation failed for %s. "
            "Payment remains pending.",
            checkout_id,
        )
        return callback_response()

    duplicate = db.session.scalar(
        select(Payment).where(
            Payment.transaction_code == str(receipt),
            Payment.id != payment.id,
        )
    )

    if duplicate:
        current_app.logger.error(
            "Duplicate M-Pesa receipt detected: %s",
            receipt,
        )
        return callback_response()

    order = db.session.scalar(
        select(Order)
        .where(Order.id == payment.order_id)
        .with_for_update()
    )

    if order is None:
        current_app.logger.error(
            "Order missing for payment %s",
            payment.id,
        )
        return callback_response()

    if order.payment_status == "paid":
        current_app.logger.warning(
            "Order %s is already paid by another payment.",
            order.order_number,
        )
        return callback_response()

    try:
        payment.status = "paid"
        payment.transaction_code = str(receipt)
        payment.paid_at = datetime.now(timezone.utc)

        payment.provider_metadata = {
            **(payment.provider_metadata or {}),
            "stage": "safaricom_verified_paid",
            "callback_result_code": callback_result_code,
            "callback_result_description": str(
                callback.get("ResultDesc", "")
            )[:500],
            "query_result_code": query_result_code,
            "query_result_description": str(
                query_result.get("ResultDesc", "")
            )[:500],
            "callback_amount": str(received_amount),
            "callback_phone": received_phone,
            "callback_transaction_date": metadata.get(
                "TransactionDate"
            ),
        }

        order.payment_status = "paid"

        if order.status == "pending":
            order.status = "processing"

        if order.delivery and not order.delivery.estimated_delivery_date:
            order.delivery.estimated_delivery_date = (
                datetime.now(timezone.utc) + timedelta(hours=24)
            )

        db.session.commit()

        current_app.logger.info(
            "Safaricom-verified payment recorded for order %s; "
            "receipt %s",
            order.order_number,
            receipt,
        )

    except Exception:
        db.session.rollback()
        current_app.logger.exception(
            "Could not save verified M-Pesa payment: %s",
            checkout_id,
        )
        return jsonify({
            "ResultCode": 1,
            "ResultDesc": "Unable to record payment result",
        }), 500

    return callback_response()

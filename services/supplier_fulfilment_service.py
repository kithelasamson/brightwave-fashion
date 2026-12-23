from datetime import datetime, timezone

from models import Inventory


def deduct_supplier_fulfilment_inventory(fulfilment):
    """
    Deduct only this supplier's products for this order.
    The caller owns the transaction and must commit or roll back.
    """
    if fulfilment.inventory_deducted_at is not None:
        return 0

    order = fulfilment.order

    if order.payment_status != "paid":
        raise ValueError(
            "Supplier stock cannot be deducted before payment is verified."
        )

    if order.status == "cancelled":
        raise ValueError("Cancelled orders cannot be dispatched.")

    quantities = {}

    for item in order.items:
        if item.supplier_id != fulfilment.supplier_id:
            continue

        if item.quantity is None or item.quantity < 1:
            raise ValueError("The order contains an invalid item quantity.")

        quantities[item.product_id] = (
            quantities.get(item.product_id, 0) + item.quantity
        )

    if not quantities:
        raise ValueError(
            "This supplier has no products in the selected order."
        )

    locked_inventory = {}

    # Validate every product before making any stock changes.
    for product_id in sorted(quantities):
        inventory = (
            Inventory.query
            .filter_by(product_id=product_id)
            .with_for_update()
            .first()
        )

        if inventory is None:
            raise ValueError(
                f"Inventory for product ID {product_id} is missing."
            )

        if inventory.supplier_id != fulfilment.supplier_id:
            raise ValueError(
                f"Product ID {product_id} is no longer assigned to "
                "this supplier. Verify the product assignment."
            )

        quantity = quantities[product_id]

        if inventory.reserved_stock < quantity:
            raise ValueError(
                f"Reserved stock for product ID {product_id} is insufficient."
            )

        if inventory.supplier_stock < quantity:
            raise ValueError(
                f"Supplier stock for product ID {product_id} is insufficient."
            )

        locked_inventory[product_id] = inventory

    total_units = 0

    for product_id, quantity in quantities.items():
        inventory = locked_inventory[product_id]
        inventory.supplier_stock -= quantity
        inventory.reserved_stock -= quantity
        total_units += quantity

    fulfilment.inventory_deducted_at = datetime.now(timezone.utc)

    return total_units

from models import Inventory


def release_order_reservations(order):
    """Release an order's reserved stock without committing the transaction."""
    quantities = {}

    for item in order.items:
        if item.quantity is None or item.quantity < 1:
            raise ValueError("The order contains an invalid item quantity.")

        quantities[item.product_id] = (
            quantities.get(item.product_id, 0) + item.quantity
        )

    if not quantities:
        raise ValueError("This order has no items whose stock can be released.")

    locked_inventory = {}

    # Validate every inventory record before changing any stock.
    for product_id in sorted(quantities):
        inventory = (
            Inventory.query
            .filter_by(product_id=product_id)
            .with_for_update()
            .first()
        )

        if inventory is None:
            raise ValueError(
                f"Inventory for product ID {product_id} is missing. "
                "No stock was released."
            )

        if inventory.reserved_stock < quantities[product_id]:
            raise ValueError(
                f"Reserved stock for product ID {product_id} is insufficient. "
                "No stock was released."
            )

        locked_inventory[product_id] = inventory

    for product_id, quantity in quantities.items():
        locked_inventory[product_id].reserved_stock -= quantity

    return sum(quantities.values())


def deduct_order_inventory(order):
    """
    Deduct supplier stock and clear reservations exactly once per order.
    The caller owns the database transaction and must commit or roll back.
    """
    from datetime import datetime, timezone

    if order.inventory_deducted_at is not None:
        return 0

    if order.payment_status != "paid":
        raise ValueError(
            "Supplier stock cannot be deducted until payment is verified."
        )

    quantities = {}
    supplier_ids = {}

    for item in order.items:
        if item.quantity is None or item.quantity < 1:
            raise ValueError("The order contains an invalid item quantity.")

        product_id = item.product_id
        supplier_id = item.supplier_id

        if product_id in supplier_ids and supplier_ids[product_id] != supplier_id:
            raise ValueError(
                "The order contains conflicting suppliers for the same product."
            )

        quantities[product_id] = quantities.get(product_id, 0) + item.quantity
        supplier_ids[product_id] = supplier_id

    if not quantities:
        raise ValueError("This order has no items to fulfil.")

    locked_inventory = {}

    # Validate every product before changing any stock.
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

        if inventory.supplier_id != supplier_ids[product_id]:
            raise ValueError(
                f"The supplier assigned to product ID {product_id} "
                "has changed. Verify the supplier before dispatch."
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

    order.inventory_deducted_at = datetime.now(timezone.utc)

    return total_units

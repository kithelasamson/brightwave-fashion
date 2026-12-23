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

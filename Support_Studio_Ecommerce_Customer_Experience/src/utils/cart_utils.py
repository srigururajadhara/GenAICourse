
from src.utils.excel_utils import find_product


def add_to_cart(cart, product_id, quantity=1):
    """Add a product to the cart or increase its quantity."""
    products = find_product(product_id)

    product = next(
        (
            item for item in products
            if str(item["product_id"]).lower() == product_id.lower()
        ),
        None,
    )

    if not product:
        return False, "Product not found."

    if quantity <= 0:
        return False, "Quantity must be greater than zero."

    current_quantity = cart.get(product_id, {}).get("quantity", 0)
    new_quantity = current_quantity + quantity

    if new_quantity > product["stock_quantity"]:
        return False, "Requested quantity exceeds available stock."

    cart[product_id] = {
        "product_id": product["product_id"],
        "product_name": product["product_name"],
        "price": product["price"],
        "quantity": new_quantity,
    }

    return True, f"{product['product_name']} added to cart."


def update_cart_quantity(cart, product_id, quantity):
    """Update the quantity of an existing cart item."""
    if product_id not in cart:
        return False, "Product is not in the cart."

    if quantity <= 0:
        return False, "Quantity must be greater than zero."

    products = find_product(product_id)
    product = next(
        (
            item for item in products
            if str(item["product_id"]).lower() == product_id.lower()
        ),
        None,
    )

    if not product:
        return False, "Product not found."

    if quantity > product["stock_quantity"]:
        return False, "Requested quantity exceeds available stock."

    cart[product_id]["quantity"] = quantity
    return True, "Cart quantity updated."


def remove_from_cart(cart, product_id):
    """Remove a product from the cart."""
    if product_id not in cart:
        return False, "Product is not in the cart."

    del cart[product_id]
    return True, "Product removed from cart."


def get_cart_total(cart):
    """Calculate the total price of all cart items."""
    return sum(
        item["price"] * item["quantity"]
        for item in cart.values()
    )


def get_cart_summary(cart):
    """Return cart items and the total amount."""
    return {
        "items": list(cart.values()),
        "total": get_cart_total(cart),
            "item_count": sum(
            item["quantity"] for item in cart.values()
        ),
    }

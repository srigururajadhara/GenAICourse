from src.config import PROMO_CODES
from src.utils.excel_utils import get_product_by_id, find_product


def _resolve_product(product_id: str):
    product = get_product_by_id(product_id)
    if product:
        return product
    matches = find_product(product_id)
    return next(
        (item for item in matches if str(item["product_id"]).lower() == str(product_id).lower()),
        None,
    )


def add_to_cart(cart: dict, product_id: str, quantity: int = 1):
    product = _resolve_product(product_id)
    if not product:
        return False, "Product not found."
    if quantity <= 0:
        return False, "Quantity must be greater than zero."
    pid = str(product["product_id"])
    new_quantity = int(cart.get(pid, {}).get("quantity", 0)) + int(quantity)
    available = int(product.get("stock_quantity", 0) or 0)
    if new_quantity > available:
        return False, f"Only {available} unit(s) of {product['product_name']} available in stock."
    cart[pid] = {
        "product_id": pid,
        "product_name": str(product["product_name"]),
        "category": str(product.get("category", "")),
        "price": float(product["price"]),
        "quantity": new_quantity,
    }
    return True, f"Added {quantity} × {product['product_name']} to your cart."


def update_cart_quantity(cart: dict, product_id: str, quantity: int):
    if product_id not in cart:
        return False, "Product is not in the cart."
    if quantity <= 0:
        return False, "Quantity must be greater than zero."
    product = _resolve_product(product_id)
    if not product:
        return False, "Product not found."
    available = int(product.get("stock_quantity", 0) or 0)
    if quantity > available:
        return False, f"Only {available} unit(s) of {product['product_name']} available in stock."
    cart[product_id]["quantity"] = int(quantity)
    return True, f"Updated {cart[product_id]['product_name']} quantity to {quantity}."


def remove_from_cart(cart: dict, product_id: str):
    if product_id not in cart:
        return False, "Product is not in the cart."
    name = cart[product_id]["product_name"]
    del cart[product_id]
    return True, f"Removed {name} from your cart."


def get_cart_subtotal(cart: dict) -> float:
    return round(sum(float(item["price"]) * int(item["quantity"]) for item in cart.values()), 2)


def validate_promo_code(code: str, subtotal: float):
    normalized = str(code or "").strip().upper()
    if not normalized:
        return False, 0.0, "No promo code applied."
    rule = PROMO_CODES.get(normalized)
    if not rule:
        valid = ", ".join(PROMO_CODES.keys())
        return False, 0.0, f"Invalid promo code '{normalized}'. Try: {valid}."
    if subtotal < rule["min_subtotal"]:
        return False, 0.0, f"Code {normalized} requires a minimum subtotal of ₹{rule['min_subtotal']:,.0f}."
    discount = round(subtotal * (rule["discount_pct"] / 100.0), 2)
    return True, discount, f"Applied {normalized} ({rule['label']}) — saved ₹{discount:,.2f}."


def get_cart_total(cart: dict, promo_code: str = "") -> float:
    subtotal = get_cart_subtotal(cart)
    ok, discount, _ = validate_promo_code(promo_code, subtotal)
    return round(max(0.0, subtotal - (discount if ok else 0.0)), 2)


def get_cart_summary(cart: dict, promo_code: str = "") -> dict:
    subtotal = get_cart_subtotal(cart)
    ok, discount, promo_msg = validate_promo_code(promo_code, subtotal) if promo_code else (False, 0.0, "")
    total = round(max(0.0, subtotal - (discount if ok else 0.0)), 2)
    return {
        "items": list(cart.values()),
        "subtotal": subtotal,
        "promo_code": str(promo_code or "").strip().upper() if ok else "",
        "discount": discount if ok else 0.0,
        "promo_message": promo_msg,
        "total": total,
        "item_count": sum(int(item["quantity"]) for item in cart.values()),
    }

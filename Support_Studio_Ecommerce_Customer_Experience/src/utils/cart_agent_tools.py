from datetime import datetime
import re
import uuid

import streamlit as st
from crewai.tools import tool

from src.utils.cart_utils import add_to_cart, update_cart_quantity, remove_from_cart, get_cart_summary
from src.utils.excel_utils import append_cart_query


def _record_cart_query(question, action, status="SUCCESS", product_id=""):
    cart = st.session_state.get("cart", {})
    summary = get_cart_summary(cart)
    cart_id = st.session_state.get("cart_id", "")
    items_summary = ", ".join(f"{item['product_name']} x{item['quantity']}" for item in summary["items"]) or "Cart is empty"
    append_cart_query({
        "query_id": "CQ-" + uuid.uuid4().hex[:10].upper(),
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "customer_id": st.session_state.get("customer_id", ""),
        "cart_id": cart_id,
        "product_ids": product_id or ", ".join(cart.keys()),
        "items_summary": items_summary,
        "cart_total": summary["total"],
        "query_text": question,
        "query_type": action,
        "resolution_status": status,
        "escalation_id": "",
    })


def process_customer_cart_request(customer_request: str) -> str:
    """View or perform a cart action in the current customer session. Supports add, quantity update, remove, clear and view cart. Always use this tool for cart requests; it logs the action to Cart_Queries.xlsx."""
    request = customer_request.strip()
    normalized = request.lower()
    cart = st.session_state.setdefault("cart", {})

    if any(x in normalized for x in ("clear my cart", "clear cart", "empty my cart", "empty cart", "remove everything from my cart", "clear my entire cart")):
        if not cart:
            _record_cart_query(request, "CLEAR_CART", "NO_CHANGE")
            return "Your cart is already empty."
        cart.clear()
        _record_cart_query(request, "CLEAR_CART")
        return "Your cart has been cleared."

    if any(x in normalized for x in ("show my cart", "view my cart", "check my cart", "what is in my cart", "what's in my cart", "cart summary", "show cart", "view cart", "cart total", "cart items", "my basket", "what is in my basket", "how much is in my cart")):
        summary = get_cart_summary(cart)
        _record_cart_query(request, "VIEW_CART")
        if not summary["items"]:
            return "Your cart is currently empty."
        lines = [f"- {item['product_name']} × {item['quantity']} — ₹{item['price'] * item['quantity']:,.2f}" for item in summary["items"]]
        return "Your cart:\n" + "\n".join(lines) + f"\n\nTotal: ₹{summary['total']:,.2f}"

    # Match a product name from the catalog against the request.
    products = []
    try:
        from src.utils.excel_utils import read_products
        products = read_products()
    except Exception:
        pass
    matched = next((p for p in products if str(p.get("product_name", "")).lower() in normalized), None)
    if matched is None:
        product_id_match = next((p for p in products if str(p.get("product_id", "")).lower() in normalized), None)
        matched = product_id_match
    if matched is None:
        _record_cart_query(request, "CART_QUERY", "NEEDS_PRODUCT")
        return "Please mention the exact product name or product ID so I can update your cart."

    product_id = str(matched["product_id"])
    product_name = str(matched["product_name"])
    quantity_match = re.search(r"\b(\d+)\b", normalized)
    quantity = int(quantity_match.group(1)) if quantity_match else 1

    if any(x in normalized for x in ("remove", "delete", "take out")):
        if product_id not in cart:
            _record_cart_query(request, "REMOVE_ITEM", "NOT_IN_CART", product_id)
            return f"{product_name} is not currently in your cart."
        quantity_match = re.search(r"\b(\d+)\b", normalized)
        remove_quantity = int(quantity_match.group(1)) if quantity_match else cart[product_id]["quantity"]
        current_quantity = int(cart[product_id]["quantity"])
        if remove_quantity >= current_quantity:
            success, message = remove_from_cart(cart, product_id)
        else:
            success, message = update_cart_quantity(cart, product_id, current_quantity - remove_quantity)
            message = f"Removed {remove_quantity} from {product_name}. {message}"
        _record_cart_query(request, "REMOVE_QUANTITY", "SUCCESS" if success else "FAILED", product_id)
        return message

    if any(x in normalized for x in ("update", "change", "set quantity", "quantity to")):
        if product_id not in cart:
            _record_cart_query(request, "UPDATE_QUANTITY", "NOT_IN_CART", product_id)
            return f"{product_name} is not currently in your cart."
        numbers = re.findall(r"\b(\d+)\b", normalized)
        if not numbers:
            return "Please tell me the new quantity."
        quantity = int(numbers[-1])
        success, message = update_cart_quantity(cart, product_id, quantity)
        _record_cart_query(request, "UPDATE_QUANTITY", "SUCCESS" if success else "FAILED", product_id)
        return message

    if any(x in normalized for x in ("add", "put", "include", "buy")):
        add_match = re.search(r"\b(?:add|put|include|buy)\s+(\d+)\b", normalized)
        quantity = int(add_match.group(1)) if add_match else 1
        success, message = add_to_cart(cart, product_id, quantity)
        _record_cart_query(request, "ADD_ITEM", "SUCCESS" if success else "FAILED", product_id)
        if success:
            summary = get_cart_summary(cart)
            return f"{message}\nCart now has {summary['item_count']} item(s), total ₹{summary['total']:,.2f}."
        return message

    _record_cart_query(request, "CART_QUERY", "UNSUPPORTED", product_id)
    return "I can help you view, add, remove, clear, or change the quantity in your cart."



@tool("Manage Customer Cart")
def manage_customer_cart(customer_request: str) -> str:
    """View or perform a cart action in the current customer session. Supports add, quantity update, remove, clear and view cart. Logs the action to Cart_Queries.xlsx."""
    return process_customer_cart_request(customer_request)

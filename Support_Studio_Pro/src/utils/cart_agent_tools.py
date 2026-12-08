from datetime import datetime
import re
import uuid

try:
    import streamlit as st
except ImportError:
    class _DummyState(dict):
        def setdefault(self, k, d=None):
            return super().setdefault(k, d)
    class _DummySt:
        session_state = _DummyState()
    st = _DummySt()

try:
    from crewai.tools import tool
except ImportError:
    def tool(*args, **kwargs):
        def _dec(fn):
            return fn
        return _dec

from src.utils.cart_utils import (
    add_to_cart, update_cart_quantity, remove_from_cart,
    get_cart_summary, validate_promo_code,
)
from src.utils.excel_utils import read_products, append_cart_query, create_order_from_cart


def _record_cart_query(question: str, action: str, status: str = "SUCCESS", product_id: str = ""):
    cart = st.session_state.get("cart", {})
    promo = st.session_state.get("promo_code", "")
    summary = get_cart_summary(cart, promo)
    cart_id = st.session_state.get("cart_id", "CART-SESSION")
    items_summary = (
        ", ".join(f"{item['product_name']} x{item['quantity']}" for item in summary["items"])
        or "Cart is empty"
    )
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


def _is_clear_cart_request(normalized: str) -> bool:
    clean = re.sub(r"[^a-z0-9\s]", " ", normalized).strip()
    clean = re.sub(r"\s+", " ", clean)
    exact_phrases = (
        "clear",
        "clear cart",
        "clear my cart",
        "clear the cart",
        "clear entire cart",
        "clear all",
        "clear all items",
        "empty",
        "empty cart",
        "empty my cart",
        "empty the cart",
        "remove all",
        "remove all items",
        "remove all items in my cart",
        "remove all items from my cart",
        "remove everything",
        "remove everything from my cart",
        "delete all",
        "delete all items",
        "delete everything",
        "reset cart",
        "wipe cart",
    )
    if clean in exact_phrases:
        return True
    if re.search(r"\b(clear|empty|wipe|reset)\b.*\b(cart|basket|items?)\b", clean):
        return True
    if re.search(r"\b(remove|delete)\s+(all|everything)\b", clean):
        return True
    return False


def execute_cart_request(customer_request: str) -> str:
    request = str(customer_request or "").strip()
    normalized = request.lower()
    cart = st.session_state.setdefault("cart", {})
    promo = st.session_state.get("promo_code", "")

    if _is_clear_cart_request(normalized):
        if not cart:
            st.session_state["promo_code"] = ""
            _record_cart_query(request, "CLEAR_CART", "NO_CHANGE")
            return "Your cart is already empty."
        cart.clear()
        st.session_state["cart"] = cart
        st.session_state["promo_code"] = ""
        _record_cart_query(request, "CLEAR_CART", "SUCCESS")
        return "All items have been removed from your cart. Your cart is now empty."

    promo_match = re.search(r"\b(?:promo|coupon|code|discount)\s*(?:code)?\s*[:=]?\s*([A-Za-z0-9]{4,16})\b", request, re.IGNORECASE)
    if promo_match or any(code.lower() in normalized for code in ("welcome10", "studio15")):
        code = promo_match.group(1).upper() if promo_match else ("STUDIO15" if "studio15" in normalized else "WELCOME10")
        summary = get_cart_summary(cart)
        ok, discount, msg = validate_promo_code(code, summary["subtotal"])
        if ok:
            st.session_state["promo_code"] = code
            new_summary = get_cart_summary(cart, code)
            _record_cart_query(request, "APPLY_PROMO", "SUCCESS")
            return f"{msg}\nUpdated Cart Total: ₹{new_summary['total']:,.2f} (Subtotal ₹{new_summary['subtotal']:,.2f})."
        _record_cart_query(request, "APPLY_PROMO", "FAILED")
        return msg

    if any(x in normalized for x in ("checkout", "place order", "place my order", "confirm order", "complete purchase")):
        if not cart:
            _record_cart_query(request, "CHECKOUT", "EMPTY_CART")
            return "Your cart is empty. Add at least one product before placing an order."
        summary = get_cart_summary(cart, promo)
        customer_id = st.session_state.get("customer_id", "") or "CUST1002"
        order = create_order_from_cart(customer_id, cart, summary["total"])
        st.session_state["order_id"] = order["order_id"]
        cart.clear()
        st.session_state["promo_code"] = ""
        _record_cart_query(request, "CHECKOUT", "ORDER_PLACED", order["product_ids"])
        return (
            f"Order **{order['order_id']}** has been placed for customer **{order['customer_id']}**!\n"
            f"- Items: {order['quantity_summary']}\n"
            f"- Total Paid: ₹{order['order_total']:,.2f}\n"
            f"- Tracking Reference: `{order['tracking_ref']}`\n"
            f"- Status: {order['order_status']} ({order['delivery_status']})"
        )

    if any(x in normalized for x in (
        "show my cart", "view my cart", "check my cart", "what is in my cart",
        "what's in my cart", "cart summary", "show cart", "view cart", "cart total",
        "cart items", "my basket", "what is in my basket", "how much is in my cart",
    )):
        summary = get_cart_summary(cart, promo)
        _record_cart_query(request, "VIEW_CART")
        if not summary["items"]:
            return "Your cart is currently empty. Browse the Product Studio to add items!"
        lines = [
            f"- **{item['product_name']}** ({item['product_id']}) × {item['quantity']} — ₹{item['price'] * item['quantity']:,.2f}"
            for item in summary["items"]
        ]
        footer = f"\n\n**Subtotal:** ₹{summary['subtotal']:,.2f}"
        if summary["discount"] > 0:
            footer += f"\n**Promo ({summary['promo_code']}):** -₹{summary['discount']:,.2f}"
        footer += f"\n**Total:** ₹{summary['total']:,.2f}"
        return "Here is your current cart:\n" + "\n".join(lines) + footer

    products = read_products()
    products_sorted = sorted(products, key=lambda p: len(str(p.get("product_name", ""))), reverse=True)
    matched = next((p for p in products_sorted if str(p.get("product_name", "")).lower() in normalized), None)
    if matched is None:
        matched = next((p for p in products_sorted if str(p.get("product_id", "")).lower() in normalized), None)
    if matched is None:
        _record_cart_query(request, "CART_QUERY", "NEEDS_PRODUCT")
        return "Please mention the exact product name or product ID (e.g., Wireless Mouse or PROD001) so I can update your cart."

    product_id = str(matched["product_id"])
    product_name = str(matched["product_name"])

    if any(x in normalized for x in ("remove", "delete", "take out")):
        if product_id not in cart:
            _record_cart_query(request, "REMOVE_ITEM", "NOT_IN_CART", product_id)
            return f"{product_name} is not currently in your cart."
        qty_match = re.search(r"\b(?:remove|delete|take out)\s+(\d+)\b", normalized)
        current_qty = int(cart[product_id]["quantity"])
        remove_qty = int(qty_match.group(1)) if qty_match else current_qty
        if remove_qty >= current_qty:
            success, message = remove_from_cart(cart, product_id)
        else:
            success, message = update_cart_quantity(cart, product_id, current_qty - remove_qty)
            message = f"Removed {remove_qty} × {product_name}. {message}"
        _record_cart_query(request, "REMOVE_ITEM", "SUCCESS" if success else "FAILED", product_id)
        summary = get_cart_summary(cart, st.session_state.get("promo_code", ""))
        return f"{message}\nCart now has {summary['item_count']} item(s), total ₹{summary['total']:,.2f}."

    if any(x in normalized for x in ("update", "change", "set quantity", "quantity to")):
        if product_id not in cart:
            _record_cart_query(request, "UPDATE_QUANTITY", "NOT_IN_CART", product_id)
            return f"{product_name} is not currently in your cart."
        cleaned = re.sub(re.escape(product_id.lower()), "", normalized)
        numbers = re.findall(r"\b(\d+)\b", cleaned)
        if not numbers:
            return "Please specify the new quantity (for example, 'Change Wireless Mouse quantity to 2')."
        quantity = int(numbers[-1])
        success, message = update_cart_quantity(cart, product_id, quantity)
        _record_cart_query(request, "UPDATE_QUANTITY", "SUCCESS" if success else "FAILED", product_id)
        summary = get_cart_summary(cart, st.session_state.get("promo_code", ""))
        return f"{message}\nCart now has {summary['item_count']} item(s), total ₹{summary['total']:,.2f}."

    if any(x in normalized for x in ("add", "put", "include", "buy")):
        cleaned = re.sub(re.escape(product_id.lower()), "", normalized)
        add_match = re.search(r"\b(?:add|put|include|buy)\s+(\d+)\b", cleaned)
        qty_match = add_match or re.search(r"\b(\d+)\s*(?:x|units?|pcs?)\b", cleaned)
        quantity = int(qty_match.group(1)) if qty_match else 1
        success, message = add_to_cart(cart, product_id, quantity)
        _record_cart_query(request, "ADD_ITEM", "SUCCESS" if success else "FAILED", product_id)
        if success:
            summary = get_cart_summary(cart, st.session_state.get("promo_code", ""))
            return f"{message}\nCart now has {summary['item_count']} item(s), total ₹{summary['total']:,.2f}."
        return message

    _record_cart_query(request, "CART_QUERY", "UNSUPPORTED", product_id)
    return "I can help you view, add, remove, clear, update quantities, apply promo codes (WELCOME10 / STUDIO15), or place your order."


@tool("Manage Customer Cart")
def manage_customer_cart(customer_request: str) -> str:
    """View or perform a cart action in the current customer session. Supports add, update quantity, remove, clear, view cart, apply promo code, and checkout. Logs every action to Cart_Queries.xlsx."""
    return execute_cart_request(customer_request)

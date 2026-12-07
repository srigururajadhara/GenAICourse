
import re
import uuid
from datetime import datetime

import streamlit as st

from src.utils.managing_chat_utils import ask_managing_agent
from src.utils.excel_utils import (
    find_product,
    read_products,
    append_cart_query,
)
from src.utils.cart_utils import (
    add_to_cart,
    update_cart_quantity,
    remove_from_cart,
    get_cart_summary,
)


# ==================================================
# PAGE CONFIGURATION
# ==================================================

st.set_page_config(
    page_title="Ecommerce Customer Support",
    page_icon="🛍️",
    layout="centered",
)


# ==================================================
# CUSTOM CSS
# ==================================================

st.markdown(
    """
    <style>
    .stApp {
        background-color: #f7f9fc;
    }

    .main .block-container {
        max-width: 850px;
        padding-top: 2rem;
        padding-bottom: 2rem;
    }

    .welcome-card {
        background: white;
        padding: 28px;
        border-radius: 18px;
        border: 1px solid #e5eaf2;
        margin-bottom: 24px;
    }

    .welcome-title {
        font-size: 30px;
        font-weight: 700;
        color: #1f2937;
        margin-bottom: 8px;
    }

    .welcome-subtitle {
        font-size: 16px;
        color: #6b7280;
    }

    .stChatMessage {
        border-radius: 14px;
    }

    div[data-testid="stChatInput"] {
        border-radius: 16px;
    }

    .footer {
        text-align: center;
        color: #9ca3af;
        font-size: 13px;
        padding-top: 20px;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


# ==================================================
# SESSION STATE
# ==================================================

if "messages" not in st.session_state:
    st.session_state.messages = []

if "pending_question" not in st.session_state:
    st.session_state.pending_question = None

if "cart" not in st.session_state:
    st.session_state.cart = {}

if "cart_id" not in st.session_state:
    st.session_state.cart_id = (
        "CART-" + uuid.uuid4().hex[:10].upper()
    )

if "customer_id" not in st.session_state:
    st.session_state.customer_id = ""


# ==================================================
# CART SUMMARY HELPERS
# ==================================================

def get_current_cart_summary():
    """
    Return the current cart summary using cart_utils.
    """

    return get_cart_summary(
        st.session_state.cart
    )


def get_cart_snapshot():
    """
    Create a readable snapshot of the cart.
    """

    summary = get_current_cart_summary()

    if not summary["items"]:
        return "Cart is empty"

    items = []

    for item in summary["items"]:
        items.append(
            f"{item['product_name']} "
            f"x{item['quantity']}"
        )

    return ", ".join(items)


# ==================================================
# CART QUERY LOGGING
# ==================================================

def log_cart_query(
    question,
    action,
    product_id="",
    product_name="",
    quantity="",
    status="SUCCESS",
    extra_details="",
    product_ids_override=None,
):
    """
    Log cart operations using the exact columns
    in Cart_Query_Log.

    Excel columns:
        query_id
        timestamp
        customer_id
        cart_id
        product_ids
        items_summary
        cart_total
        query_text
        query_type
        resolution_status
        escalation_id
    """

    summary = get_current_cart_summary()

    # Determine product IDs for this action
    if product_ids_override is not None:
        product_ids = product_ids_override

    elif product_id:
        product_ids = [str(product_id)]

    else:
        product_ids = list(
            st.session_state.cart.keys()
        )

    if isinstance(product_ids, list):
        product_ids_text = ", ".join(
            dict.fromkeys(product_ids)
        )
    else:
        product_ids_text = str(product_ids)

    # Action details
    action_details = action

    if product_name:
        action_details += (
            f": Product={product_name}"
        )

    if quantity != "":
        action_details += (
            f", Quantity={quantity}"
        )

    if extra_details:
        action_details += (
            f". {extra_details}"
        )

    # Cart state after action
    cart_snapshot = get_cart_snapshot()

    items_summary = (
        f"{action_details}. "
        f"Cart after action: {cart_snapshot}"
    )

    record = {
        "query_id": (
            "CART-Q-"
            + uuid.uuid4().hex[:10].upper()
        ),
        "timestamp": datetime.now().strftime(
            "%Y-%m-%d %H:%M:%S"
        ),
        "customer_id": st.session_state.get(
            "customer_id", ""
        ),
        "cart_id": st.session_state.cart_id,
        "product_ids": product_ids_text,
        "items_summary": items_summary,
        "cart_total": summary["total"],
        "query_text": question,
        "query_type": action,
        "resolution_status": status,
        "escalation_id": "",
    }

    try:
        append_cart_query(record)

    except Exception as error:
        st.warning(
            "Cart action completed, but logging failed: "
            f"{error}"
        )


# ==================================================
# PRODUCT CATALOG
# ==================================================

def handle_product_browse(question):
    """
    Show available products when the customer
    requests the catalog.
    """

    question_lower = question.lower()

    browse_phrases = [
        "show all products",
        "show products",
        "list products",
        "available products",
        "what products are available",
        "what products do you have",
        "which products are available",
        "browse products",
        "product catalog",
        "show me products",
        "what can i buy",
    ]

    if not any(
        phrase in question_lower
        for phrase in browse_phrases
    ):
        return None

    products = read_products()

    if not products:
        return (
            "Sorry, no products were found "
            "in the catalog."
        )

    available_products = [
        product
        for product in products
        if int(product.get("stock_quantity", 0)) > 0
    ]

    if not available_products:
        return (
            "There are currently no products in stock."
        )

    response = "**Our available products:**\n\n"

    for product in available_products:
        product_name = product.get(
            "product_name", "Unknown"
        )

        product_id = product.get(
            "product_id", ""
        )

        price = float(
            product.get("price", 0)
        )

        stock = int(
            product.get("stock_quantity", 0)
        )

        response += (
            f"- **{product_name}** "
            f"({product_id}) — "
            f"₹{price:,.2f} "
            f"· {stock} in stock\n"
        )

    response += (
        f"\n**Total available products:** "
        f"{len(available_products)}\n\n"
        "You can ask about any product or say "
        "'Add 1 Wireless Mouse to my cart'."
    )

    return response


# ==================================================
# FIND PRODUCT IN CART
# ==================================================

def find_cart_product(product_text):
    """
    Find a product in the cart by exact name,
    product ID, or unique partial name.

    Returns:
        product_id, item

    If ambiguous:
        None, {"error": message}

    If not found:
        None, None
    """

    search_text = product_text.lower().strip()

    search_text = re.sub(
        r"^(the|my)\s+",
        "",
        search_text,
    ).strip()

    cart_items = list(
        st.session_state.cart.items()
    )

    # Exact product name or ID
    exact_matches = [
        (product_id, item)
        for product_id, item in cart_items
        if (
            str(item["product_name"]).lower().strip()
            == search_text
            or str(product_id).lower().strip()
            == search_text
        )
    ]

    if len(exact_matches) == 1:
        return exact_matches[0]

    # Unique partial product name
    partial_matches = [
        (product_id, item)
        for product_id, item in cart_items
        if search_text
        in str(item["product_name"]).lower()
    ]

    if len(partial_matches) == 1:
        return partial_matches[0]

    if len(partial_matches) > 1:
        names = [
            item["product_name"]
            for _, item in partial_matches
        ]

        return None, {
            "error": (
                "I found multiple matching products: "
                + ", ".join(names)
                + ". Please specify the full product name."
            )
        }

    return None, None


# ==================================================
# ADD TO CART
# ==================================================

def handle_add_to_cart(question):
    """
    Examples:
        Add Wireless Mouse to my cart
        Add 2 Wireless Mouse to my cart
    """

    pattern = re.compile(
        r"\badd\s+"
        r"(?:(\d+)\s+)?"
        r"(.+?)\s+"
        r"(?:to|into)\s+"
        r"(?:my\s+)?cart\b",
        re.IGNORECASE,
    )

    match = pattern.search(question)

    if not match:
        return None

    quantity_text = match.group(1)
    product_text = match.group(2).strip()

    quantity = (
        int(quantity_text)
        if quantity_text
        else 1
    )

    if quantity <= 0:
        return (
            "Please provide a quantity "
            "greater than zero."
        )

    products = find_product(product_text)

    if not products:
        return (
            f"I couldn't find a product matching "
            f"'{product_text}' in the catalog."
        )

    normalized_search = product_text.lower().strip()

    exact_matches = [
        product
        for product in products
        if (
            str(product["product_name"]).lower().strip()
            == normalized_search
            or str(product["product_id"]).lower().strip()
            == normalized_search
        )
    ]

    if exact_matches:
        product = exact_matches[0]

    else:
        matching_products = [
            product
            for product in products
            if (
                normalized_search
                in str(product["product_name"]).lower()
                or str(product["product_name"]).lower()
                in normalized_search
            )
        ]

        if len(matching_products) == 1:
            product = matching_products[0]

        elif len(matching_products) > 1:
            names = [
                item["product_name"]
                for item in matching_products
            ]

            return (
                "I found multiple matching products: "
                + ", ".join(names)
                + ". Please specify the full product name."
            )

        else:
            return (
                f"I couldn't identify the exact product "
                f"'{product_text}'. Please provide its "
                "product name or product ID."
            )

    product_id = str(product["product_id"])

    success, message = add_to_cart(
        st.session_state.cart,
        product_id,
        quantity,
    )

    log_cart_query(
        question=question,
        action="ADD_TO_CART",
        product_id=product_id,
        product_name=product["product_name"],
        quantity=quantity,
        status=(
            "SUCCESS"
            if success
            else "FAILED"
        ),
    )

    if not success:
        return message

    summary = get_current_cart_summary()

    return (
        f"{message}\n\n"
        f"**Cart summary**\n\n"
        f"Total quantity: {summary['item_count']}\n\n"
        f"Cart total: ₹{summary['total']:,.2f}"
    )


# ==================================================
# UPDATE CART QUANTITY
# ==================================================

def handle_update_cart(question):
    """
    Examples:
        Change Wireless Mouse quantity to 3
        Update Wireless Mouse quantity to 5
    """

    pattern = re.compile(
        r"\b(?:change|update|set)\s+"
        r"(.+?)\s+"
        r"(?:quantity|qty)\s+"
        r"(?:to|=)\s*(\d+)\b",
        re.IGNORECASE,
    )

    match = pattern.search(question)

    if not match:
        return None

    product_text = match.group(1).strip()
    new_quantity = int(match.group(2))

    if new_quantity <= 0:
        return (
            "Quantity must be greater than zero. "
            "To remove a product, say "
            "'Remove [product name] from my cart'."
        )

    product_id, item = find_cart_product(
        product_text
    )

    if item and "error" in item:
        return item["error"]

    if not item:
        return (
            f"{product_text} is not currently in your cart. "
            "Please add it first."
        )

    product_name = item["product_name"]

    success, message = update_cart_quantity(
        st.session_state.cart,
        product_id,
        new_quantity,
    )

    log_cart_query(
        question=question,
        action="UPDATE_CART",
        product_id=product_id,
        product_name=product_name,
        quantity=new_quantity,
        status=(
            "SUCCESS"
            if success
            else "FAILED"
        ),
    )

    if not success:
        return message

    summary = get_current_cart_summary()

    return (
        f"{product_name} quantity updated "
        f"to {new_quantity}.\n\n"
        f"**Cart summary**\n\n"
        f"Total quantity: {summary['item_count']}\n\n"
        f"Cart total: ₹{summary['total']:,.2f}"
    )


# ==================================================
# REMOVE QUANTITY OR PRODUCT FROM CART
# ==================================================

def handle_remove_from_cart(question):
    """
    Examples:
        Remove 1 Wireless Mouse from my cart
        Remove 2 Wireless Mouse from my cart
        Remove Wireless Mouse from my cart
        Remove all Wireless Mouse from my cart

    No quantity means remove the entire product line.
    """

    pattern = re.compile(
        r"\b(?:remove|delete)\s+"
        r"(?:(\d+|all)\s+)?"
        r"(.+?)\s+"
        r"from\s+(?:my\s+)?cart\b",
        re.IGNORECASE,
    )

    match = pattern.search(question)

    if not match:
        return None

    quantity_text = match.group(1)
    product_text = match.group(2).strip()

    product_id, item = find_cart_product(
        product_text
    )

    if item and "error" in item:
        return item["error"]

    if not item:
        return (
            f"{product_text} is not currently "
            "in your cart."
        )

    product_name = item["product_name"]
    current_quantity = int(item["quantity"])

    # No quantity means remove the whole product
    if (
        quantity_text is None
        or quantity_text.lower() == "all"
    ):
        remove_quantity = current_quantity

    else:
        remove_quantity = int(quantity_text)

    if remove_quantity <= 0:
        return (
            "Please provide a quantity "
            "greater than zero."
        )

    # Reject excessive removal
    if remove_quantity > current_quantity:
        log_cart_query(
            question=question,
            action="REMOVE_FROM_CART",
            product_id=product_id,
            product_name=product_name,
            quantity=remove_quantity,
            status="FAILED",
            extra_details=(
                f"Requested removal exceeds "
                f"cart quantity {current_quantity}"
            ),
        )

        return (
            f"You currently have {current_quantity} "
            f"{product_name} in your cart. "
            f"I cannot remove {remove_quantity}. "
            "Your cart has not been changed."
        )

    remaining_quantity = (
        current_quantity - remove_quantity
    )

    # Remove entire product line
    if remaining_quantity == 0:
        success, message = remove_from_cart(
            st.session_state.cart,
            product_id,
        )

    # Otherwise update quantity
    else:
        success, message = update_cart_quantity(
            st.session_state.cart,
            product_id,
            remaining_quantity,
        )

    log_cart_query(
        question=question,
        action="REMOVE_FROM_CART",
        product_id=product_id,
        product_name=product_name,
        quantity=remove_quantity,
        status=(
            "SUCCESS"
            if success
            else "FAILED"
        ),
        extra_details=(
            f"Quantity before removal: "
            f"{current_quantity}; "
            f"quantity remaining: "
            f"{remaining_quantity}"
        ),
    )

    if not success:
        return message

    summary = get_current_cart_summary()

    if remaining_quantity == 0:
        action_message = (
            f"{product_name} removed completely "
            "from your cart."
        )

    else:
        action_message = (
            f"Removed {remove_quantity} "
            f"{product_name} from your cart. "
            f"{remaining_quantity} remaining."
        )

    return (
        f"{action_message}\n\n"
        f"**Cart summary**\n\n"
        f"Total quantity: {summary['item_count']}\n\n"
        f"Cart total: ₹{summary['total']:,.2f}"
    )


# ==================================================
# CLEAR ENTIRE CART
# ==================================================

def handle_clear_cart(question):
    """
    Examples:
        Clear my cart
        Empty my cart
        Remove everything from my cart

    This is the only handler that clears all products.
    """

    question_lower = question.lower().strip()

    clear_phrases = [
        "clear my cart",
        "clear cart",
        "empty my cart",
        "empty cart",
        "remove everything from my cart",
        "remove all items from my cart",
        "delete all items from my cart",
    ]

    if not any(
        phrase in question_lower
        for phrase in clear_phrases
    ):
        return None

    if not st.session_state.cart:
        log_cart_query(
            question=question,
            action="CLEAR_CART",
            status="SUCCESS",
            extra_details="Cart was already empty",
            product_ids_override=[],
        )

        return "Your cart is already empty."

    # Capture products before clearing
    products_before_clear = []

    for product_id, item in (
        st.session_state.cart.items()
    ):
        products_before_clear.append(
            f"{item['product_name']} "
            f"x{item['quantity']}"
        )

    product_ids_before_clear = list(
        st.session_state.cart.keys()
    )

    removed_items_text = ", ".join(
        products_before_clear
    )

    # Clear all cart items
    st.session_state.cart.clear()

    log_cart_query(
        question=question,
        action="CLEAR_CART",
        status="SUCCESS",
        extra_details=(
            f"Removed items: {removed_items_text}"
        ),
        product_ids_override=(
            product_ids_before_clear
        ),
    )

    return (
        "Your entire cart has been cleared.\n\n"
        "**Cart summary**\n\n"
        "Total quantity: 0\n\n"
        "Cart total: ₹0.00"
    )


# ==================================================
# VIEW CART
# ==================================================

def handle_view_cart(question):
    """
    Show cart contents and log the view action.
    """

    question_lower = question.lower()

    view_phrases = [
        "show my cart",
        "show cart",
        "view my cart",
        "view cart",
        "check my cart",
        "check cart",
        "what is in my cart",
        "what's in my cart",
        "cart summary",
    ]

    if not any(
        phrase in question_lower
        for phrase in view_phrases
    ):
        return None

    log_cart_query(
        question=question,
        action="VIEW_CART",
        status="SUCCESS",
    )

    if not st.session_state.cart:
        return "Your cart is currently empty."

    summary = get_current_cart_summary()

    response = "**Your cart**\n\n"

    for item in summary["items"]:
        item_total = (
            item["price"] * item["quantity"]
        )

        response += (
            f"- **{item['product_name']}** "
            f"(Quantity: {item['quantity']}) "
            f"— ₹{item_total:,.2f}\n"
        )

    response += (
        f"\n**Total quantity:** "
        f"{summary['item_count']}\n\n"
        f"**Cart total:** "
        f"₹{summary['total']:,.2f}"
    )

    return response


# ==================================================
# HEADER
# ==================================================

st.markdown(
    """
    <div class="welcome-card">
        <div class="welcome-title">
            🛍️ Ecommerce Support Assistant
        </div>
        <div class="welcome-subtitle">
            Ask me about products, orders, delivery,
            returns, and customer support.
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)


# ==================================================
# SUGGESTION BUTTONS
# ==================================================

if not st.session_state.messages:

    st.markdown("### How can I help you today?")

    col1, col2 = st.columns(2)

    with col1:

        if st.button(
            "🔎 Browse products",
            use_container_width=True,
        ):
            st.session_state.pending_question = (
                "Show all available products"
            )

        if st.button(
            "📦 Check my order",
            use_container_width=True,
        ):
            st.session_state.pending_question = (
                "I want to check my order status."
            )

    with col2:

        if st.button(
            "🚚 Delivery information",
            use_container_width=True,
        ):
            st.session_state.pending_question = (
                "How long does delivery take?"
            )

        if st.button(
            "↩️ Return policy",
            use_container_width=True,
        ):
            st.session_state.pending_question = (
                "Can I return a product?"
            )


# ==================================================
# CHAT HISTORY
# ==================================================

for message in st.session_state.messages:

    with st.chat_message(message["role"]):
        st.markdown(message["content"])


# ==================================================
# CHAT INPUT
# ==================================================

question = st.chat_input(
    "Ask about products, orders, or support..."
)

if st.session_state.pending_question:
    question = st.session_state.pending_question
    st.session_state.pending_question = None


# ==================================================
# PROCESS CUSTOMER QUESTION
# ==================================================

if question:

    st.session_state.messages.append(
        {
            "role": "user",
            "content": question,
        }
    )

    with st.chat_message("user"):
        st.markdown(question)

    with st.chat_message("assistant"):

        with st.spinner("Finding the best answer..."):

            try:

                # 1. Clear entire cart
                assistant_message = (
                    handle_clear_cart(question)
                )

                # 2. Update quantity
                if assistant_message is None:
                    assistant_message = (
                        handle_update_cart(question)
                    )

                # 3. Remove quantity or product
                if assistant_message is None:
                    assistant_message = (
                        handle_remove_from_cart(question)
                    )

                # 4. Add product
                if assistant_message is None:
                    assistant_message = (
                        handle_add_to_cart(question)
                    )

                # 5. View cart
                if assistant_message is None:
                    assistant_message = (
                        handle_view_cart(question)
                    )

                # 6. Browse products
                if assistant_message is None:
                    assistant_message = (
                        handle_product_browse(question)
                    )

                # 7. Other questions go to Managing Agent
                if assistant_message is None:
                    assistant_message = (
                        ask_managing_agent(question)
                    )

            except Exception as error:

                assistant_message = (
                    "Sorry, I couldn't process your request "
                    "right now. Please try again.\n\n"
                    f"Error details: {error}"
                )

        st.markdown(assistant_message)

    st.session_state.messages.append(
        {
            "role": "assistant",
            "content": assistant_message,
        }
    )


# ==================================================
# FOOTER
# ==================================================

st.markdown(
    """
    <div class="footer">
        Ecommerce Customer Support Agent · MVP
    </div>
    """,
    unsafe_allow_html=True,
)

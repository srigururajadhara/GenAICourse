
import os
import re
import uuid
import smtplib
from datetime import datetime
from email.message import EmailMessage
from pathlib import Path

from openpyxl import load_workbook
from dotenv import load_dotenv

import streamlit as st

# Load SMTP and other local environment settings from the project .env file.
# For Gmail, SMTP_PASSWORD must contain a Google App Password, not the
# account's normal password. Keep .env private and out of version control.
load_dotenv(dotenv_path=Path(__file__).resolve().parent / ".env")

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
from src.utils.escalation_utils import (
    log_escalation,
    WORKBOOK_PATH,
    SHEET_NAME,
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

if "customer_name" not in st.session_state:
    st.session_state.customer_name = ""

if "customer_email" not in st.session_state:
    st.session_state.customer_email = ""

if "order_id" not in st.session_state:
    st.session_state.order_id = ""

if "pending_escalation" not in st.session_state:
    st.session_state.pending_escalation = None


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
# HUMAN SUPPORT ESCALATION
# ==================================================

def update_escalation_record(escalation_id, **updates):
    """Update an escalation row, adding requested columns if needed."""
    workbook_path = Path(WORKBOOK_PATH)
    if not workbook_path.exists():
        raise FileNotFoundError(
            f"Escalation workbook not found: {workbook_path}"
        )

    workbook = load_workbook(workbook_path)
    try:
        if SHEET_NAME not in workbook.sheetnames:
            raise ValueError(
                f"Worksheet '{SHEET_NAME}' not found in {workbook_path}"
            )

        worksheet = workbook[SHEET_NAME]
        headers = [
            str(cell.value).strip().lower() if cell.value is not None else ""
            for cell in worksheet[1]
        ]
        if "escalation_id" not in headers:
            raise ValueError(
                "Escalation_Log is missing the escalation_id column."
            )

        # Append new columns without shifting existing columns or records.
        for key in updates:
            normalized_key = str(key).strip().lower()
            if normalized_key not in headers:
                worksheet.cell(
                    row=1,
                    column=len(headers) + 1,
                    value=normalized_key,
                )
                headers.append(normalized_key)

        id_column = headers.index("escalation_id") + 1
        update_columns = {
            str(key).strip().lower(): headers.index(str(key).strip().lower()) + 1
            for key in updates
        }

        for row_number in range(2, worksheet.max_row + 1):
            row_id = worksheet.cell(row_number, id_column).value
            if str(row_id).strip() == str(escalation_id).strip():
                for key, value in updates.items():
                    normalized_key = str(key).strip().lower()
                    worksheet.cell(
                        row_number,
                        update_columns[normalized_key],
                    ).value = value
                workbook.save(workbook_path)
                return True

        raise ValueError(f"Escalation ID not found: {escalation_id}")
    finally:
        workbook.close()


def classify_ticket_type(question):
    """Classify the customer's query into a support-ticket category."""
    query = (question or "").lower()

    if any(term in query for term in ("return", "refund", "exchange")):
        return "Returns & Refunds"
    if any(term in query for term in (
        "order", "delivery", "shipping", "shipment", "tracking", "late parcel"
    )):
        return "Order & Delivery"
    if any(term in query for term in (
        "damaged", "defective", "broken", "warranty", "product issue"
    )):
        return "Product Issue"
    if any(term in query for term in (
        "login", "log in", "password", "account", "sign in"
    )):
        return "Account Issue"
    if any(term in query for term in (
        "payment", "paid", "charge", "invoice", "billing", "transaction"
    )):
        return "Payment Issue"
    return "General Support"


def prepare_escalation(question, reason, conversation_summary=""):
    """Create a logged ticket using whatever customer details are available."""
    customer_name = st.session_state.get("customer_name", "").strip()
    customer_email = st.session_state.get("customer_email", "").strip()
    customer_id = st.session_state.get("customer_id", "").strip()
    order_id = st.session_state.get("order_id", "").strip()
    ticket_type = classify_ticket_type(question)

    email_is_valid = bool(
        re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", customer_email)
    )
    customer_contact_status = (
        "CONTACT_AVAILABLE" if email_is_valid else "NEEDS_CUSTOMER_INFO"
    )

    escalation_id = log_escalation(
        customer_id=customer_id,
        order_id=order_id,
        customer_query=question,
        escalation_reason=reason,
        conversation_summary=conversation_summary,
        approval_status="PENDING",
        email_status="NOT_SENT",
        resolution_status="OPEN",
        customer_name=customer_name,
        customer_email=customer_email,
        ticket_type=ticket_type,
    )

    update_escalation_record(
        escalation_id,
        customer_contact_status=customer_contact_status,
    )

    escalation = {
        "escalation_id": escalation_id,
        "customer_name": customer_name,
        "customer_email": customer_email,
        "customer_id": customer_id,
        "order_id": order_id,
        "ticket_type": ticket_type,
        "customer_contact_status": customer_contact_status,
        "customer_query": question,
        "escalation_reason": reason,
        "conversation_summary": conversation_summary,
    }
    st.session_state.pending_escalation = escalation
    return escalation


def send_escalation_email(escalation):
    """Send the email only after the customer approves it."""
    required_settings = {
        "SMTP_HOST": os.getenv("SMTP_HOST"),
        "SMTP_PORT": os.getenv("SMTP_PORT"),
        "SMTP_USERNAME": os.getenv("SMTP_USERNAME"),
        "SMTP_PASSWORD": os.getenv("SMTP_PASSWORD"),
        "SUPPORT_EMAIL": os.getenv("SUPPORT_EMAIL"),
    }
    missing = [
        name for name, value in required_settings.items()
        if not value
    ]
    if missing:
        raise RuntimeError(
            "Email settings are missing: " + ", ".join(missing)
            + ". Add them to your .env file."
        )

    email = EmailMessage()
    email["Subject"] = (
        f"Customer Support Escalation: {escalation['escalation_id']}"
    )
    email["From"] = required_settings["SMTP_USERNAME"]
    email["To"] = required_settings["SUPPORT_EMAIL"]
    email.set_content(
        "A customer support escalation has been approved.\n\n"
        f"Escalation ID: {escalation['escalation_id']}\n"
        f"Ticket type: {escalation.get('ticket_type', 'General Support')}\n"
        f"Customer name: {escalation.get('customer_name', '') or 'Not provided'}\n"
        f"Customer email: {escalation.get('customer_email', '') or 'Not provided'}\n"
        f"Customer contact status: {escalation.get('customer_contact_status', 'NEEDS_CUSTOMER_INFO')}\n"
        f"Customer ID: {escalation.get('customer_id', '') or 'Not provided'}\n"
        f"Order ID: {escalation.get('order_id', '') or 'Not provided'}\n"
        f"Customer query: {escalation.get('customer_query', '')}\n"
        f"Reason: {escalation.get('escalation_reason', '')}\n"
        f"Conversation summary: "
        f"{escalation.get('conversation_summary', '')}\n\n"
        "If contact status is NEEDS_CUSTOMER_INFO, please obtain customer "
        "contact details before providing a follow-up.\n"
    )

    with smtplib.SMTP(
        required_settings["SMTP_HOST"],
        int(required_settings["SMTP_PORT"]),
        timeout=20,
    ) as server:
        server.starttls()
        server.login(
            required_settings["SMTP_USERNAME"],
            required_settings["SMTP_PASSWORD"],
        )
        server.send_message(email)


def render_escalation_approval():
    """Render approval/cancel controls for the pending escalation."""
    escalation = st.session_state.get("pending_escalation")
    if not escalation:
        return

    st.info(
        "Your support request is ready. Review it below. "
        "It will only be sent if you choose **Send support request**."
    )
    st.markdown(
        f"**Escalation ID:** {escalation['escalation_id']}  \n"
        f"**Ticket type:** {escalation.get('ticket_type', 'General Support')}  \n"
        f"**Customer name:** {escalation.get('customer_name') or 'Not provided'}  \n"
        f"**Customer email:** {escalation.get('customer_email') or 'Not provided'}  \n"
        f"**Customer ID:** {escalation.get('customer_id') or 'Not provided'}  \n"
        f"**Order ID:** {escalation.get('order_id') or 'Not provided'}  \n"
        f"**Reason:** {escalation['escalation_reason']}  \n"
        f"**Customer query:** {escalation['customer_query']}"
    )
    if escalation.get("customer_contact_status") == "NEEDS_CUSTOMER_INFO":
        st.warning(
            "Contact email is missing or invalid. This ticket will be marked "
            "NEEDS_CUSTOMER_INFO. The support team may need to request details."
        )

    approve_col, cancel_col = st.columns(2)

    with approve_col:
        if st.button(
            "Send support request",
            type="primary",
            key="approve_escalation_email",
        ):
            try:
                update_escalation_record(
                    escalation["escalation_id"],
                    approval_status="APPROVED",
                )
                send_escalation_email(escalation)
                update_escalation_record(
                    escalation["escalation_id"],
                    email_status="SENT",
                )
                st.session_state.messages.append({
                    "role": "assistant",
                    "content": (
                        f"Escalation **{escalation['escalation_id']}** "
                        "was approved and sent to the support team."
                    ),
                })
                st.session_state.pending_escalation = None
                st.rerun()
            except Exception as error:
                try:
                    update_escalation_record(
                        escalation["escalation_id"],
                        approval_status="APPROVED",
                        email_status="FAILED",
                    )
                except Exception:
                    pass
                st.error(f"Email was not sent: {error}")
                st.info(
                    "The escalation remains in the log. Check your SMTP "
                    "settings, then approve again to retry."
                )

    with cancel_col:
        if st.button(
            "Cancel",
            key="cancel_escalation_email",
        ):
            update_escalation_record(
                escalation["escalation_id"],
                approval_status="REJECTED",
                email_status="NOT_SENT",
                resolution_status="CANCELLED",
            )
            st.session_state.messages.append({
                "role": "assistant",
                "content": (
                    f"Escalation {escalation['escalation_id']} was "
                    "cancelled. No email was sent."
                ),
            })
            st.session_state.pending_escalation = None
            st.rerun()


def handle_human_support_request(question):
    """Intercept natural-language requests to contact customer support."""
    normalized = question.lower().strip()

    support_request_phrases = (
        "talk to customer support",
        "speak to customer support",
        "contact customer support",
        "connect me to customer support",
        "connect me with customer support",
        "talk to customer service",
        "speak to customer service",
        "contact customer service",
        "talk to support",
        "speak to support",
        "customer support person",
        "customer service person",
        "support representative",
        "support agent",
        "human support",
        "real person",
        "live agent",
        "talk to a person",
        "speak to a person",
        "talk to someone",
        "speak to someone",
    )

    # Use normal word-boundary expressions (single backslash in raw strings).
    support_regex = re.search(
        r"\b(?:talk|speak|connect|transfer|reach|contact|"
        r"escalate)\b.*\b(?:support|service|representative|"
        r"person|someone|agent)\b",
        normalized,
    )

    if not (
        any(phrase in normalized for phrase in support_request_phrases)
        or support_regex
    ):
        return None

    escalation = prepare_escalation(
        question=question,
        reason="Customer requested customer support",
        conversation_summary=(
            "Customer requested to contact the customer support team."
        ),
    )
    return (
        "I can help you contact our customer support team. "
        "Your support request is ready for review.\n\n"
        f"**Request ID: {escalation['escalation_id']}**\n\n"
        "Choose **Send support request** below to email the team, "
        "or choose **Cancel**."
    )


def maybe_prepare_unresolved_escalation(question, answer):
    """
    Offer a support ticket when the managing agent clearly cannot resolve
    the customer's request.

    Detect common fallback wording rather than relying on one exact sentence.
    Do not create duplicate tickets while one is awaiting approval.
    """
    answer_text = (answer or "").strip()
    answer_lower = answer_text.lower()

    if not answer_text:
        return answer_text

    # Avoid creating a second ticket while one is awaiting approval.
    if st.session_state.get("pending_escalation"):
        return answer_text

    unresolved_patterns = (
        # Support-referral wording
        r"contact (?:our |the )?customer support",
        r"contact (?:our |the )?support team",
        r"reach out to (?:our |the )?support",
        r"please contact (?:customer )?support",
        r"please reach out to support",
        # Recommendation to contact support, including gerund phrasing.
        r"recommend(?:s|ed)?\s+(?:contacting|contact|reaching out to|requesting help from|seeking help from)\s+(?:our |the )?(?:customer )?(?:support|support team|support chat|customer service)",
        # Direct the customer to request help through this support chat.
        r"(?:request|ask for|get)\s+(?:help|assistance)\s+through\s+(?:this|the)\s+(?:customer )?support chat",
        r"further assistance.{0,100}(?:support chat|support team|customer support|customer service)",
        r"human support",
        r"contact customer service",
        r"contact our customer service",
        r"talk to (?:a )?(?:human|person|support agent)",
        r"speak to (?:a )?(?:human|person|support agent)",

        # Clear statements that the assistant cannot answer or complete it
        r"i (?:am|\'m) unable to (?:help|resolve|answer|assist)",
        r"i (?:cannot|can\'t|could not|couldn\'t) (?:help|resolve|answer|assist|determine|verify)",
        r"(?:unable|not able) to (?:resolve|answer|verify|determine)",
        r"i (?:don\'t|do not) have (?:that|enough|the necessary) information",
        r"i (?:do not|don\'t) have access to",
        r"i (?:couldn\'t|could not) find (?:the|any|a) (?:answer|information|details)",
        r"the information (?:is|was) not available",
        r"not available in (?:the )?(?:faq|knowledge base|provided information)",
        r"not included in (?:the )?(?:faq|knowledge base|provided information)",
        r"i (?:can\'t|cannot) confirm",
        r"i (?:wasn\'t|was not) able to (?:resolve|answer|complete)",
    )

    if not any(re.search(pattern, answer_lower) for pattern in unresolved_patterns):
        return answer_text

    escalation = prepare_escalation(
        question=question,
        reason="The automated assistant could not resolve the customer query",
        conversation_summary=answer_text[:1000],
    )
    return (
        f"{answer_text}\n\n"
        "I couldn't fully resolve this request automatically. "
        "I can prepare a support ticket for the customer support team.\n\n"
        f"**Request ID: {escalation['escalation_id']}**\n\n"
        "Review the request below and choose **Send support request** "
        "to email the team, or choose **Cancel**."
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

    question_lower = re.sub(r"\\s+", " ", question.lower()).strip()

    clear_phrases = [
        "clear my cart",
        "clear cart",
        "clear my entire cart",
        "clear the entire cart",
        "clear entire cart",
        "clear everything from my cart",
        "clear everything in my cart",
        "empty my cart",
        "empty cart",
        "empty my entire cart",
        "empty the entire cart",
        "remove everything from my cart",
        "remove everything from cart",
        "remove all items from my cart",
        "remove all items from cart",
        "delete all items from my cart",
        "delete all items from cart",
        "delete everything from my cart",
        "delete everything from cart",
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
# OPTIONAL CUSTOMER / ORDER DETAILS
# ==================================================

# These fields are optional for creating a ticket. They help the support team
# identify the customer and contact them if follow-up is needed.
with st.expander(
    "Customer and order details (optional)",
    expanded=False,
):
    st.caption(
        "You can create a support ticket without Customer ID or Order ID. "
        "A contact email helps the support team follow up."
    )

    customer_name_input = st.text_input(
        "Customer name (optional)",
        value=st.session_state.get("customer_name", ""),
        key="support_customer_name_input",
        placeholder="Enter your name",
    )
    st.session_state.customer_name = customer_name_input.strip()

    customer_email_input = st.text_input(
        "Contact email (optional)",
        value=st.session_state.get("customer_email", ""),
        key="support_customer_email_input",
        placeholder="Enter an email for support follow-up",
    )
    st.session_state.customer_email = customer_email_input.strip()

    customer_id_input = st.text_input(
        "Customer ID (optional)",
        value=st.session_state.customer_id,
        key="support_customer_id_input",
        placeholder="Enter your Customer ID if available",
    )
    st.session_state.customer_id = customer_id_input.strip()

    order_id_input = st.text_input(
        "Order ID (optional)",
        value=st.session_state.get("order_id", ""),
        key="support_order_id_input",
        placeholder="Enter your Order ID if the issue is order-related",
    )
    st.session_state.order_id = order_id_input.strip()

    # If details are edited after a ticket is prepared but before approval,
    # sync the latest information into the pending ticket and workbook row.
    pending_ticket = st.session_state.get("pending_escalation")
    if pending_ticket:
        current_email_valid = bool(
            re.fullmatch(
                r"[^@\s]+@[^@\s]+\.[^@\s]+",
                st.session_state.customer_email,
            )
        )
        contact_status = (
            "CONTACT_AVAILABLE"
            if current_email_valid
            else "NEEDS_CUSTOMER_INFO"
        )
        changed_fields = {
            "customer_name": st.session_state.customer_name,
            "customer_email": st.session_state.customer_email,
            "customer_id": st.session_state.customer_id,
            "order_id": st.session_state.order_id,
            "customer_contact_status": contact_status,
        }
        if any(
            pending_ticket.get(field, "") != value
            for field, value in changed_fields.items()
        ):
            update_escalation_record(
                pending_ticket["escalation_id"],
                **changed_fields,
            )
            pending_ticket.update(changed_fields)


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


render_escalation_approval()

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

                # 0. Explicit human-support request
                assistant_message = (
                    handle_human_support_request(question)
                )

                # 1. Clear entire cart
                if assistant_message is None:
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
                    assistant_message = str(
                        ask_managing_agent(question)
                    ).strip()
                    assistant_message = (
                        maybe_prepare_unresolved_escalation(
                            question, assistant_message
                        )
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

    # Re-run so the approval panel appears immediately after a request.
    if st.session_state.get("pending_escalation"):
        st.rerun()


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

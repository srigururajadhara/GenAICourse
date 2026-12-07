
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

# CrewAI 1.6+ may ask interactively whether to display first-run execution
# traces. A Streamlit request must never wait for terminal input.
for _key, _value in {
    "CREWAI_TESTING": "true",
    "CREWAI_DISABLE_TELEMETRY": "true",
    "CREWAI_TRACING_ENABLED": "false",
    "CREWAI_DISABLE_TRACING": "true",
    "CREWAI_TELEMETRY": "false",
    "OTEL_SDK_DISABLED": "true",
}.items():
    os.environ[_key] = _value

from src.utils.managing_chat_utils import ask_managing_agent
from src.utils.excel_utils import (
    read_products,
    find_order,
    append_order_query,
)
from src.utils.cart_utils import get_cart_summary
from src.utils.cart_agent_tools import process_customer_cart_request
from src.utils.escalation_utils import (
    log_escalation,
    WORKBOOK_PATH,
    SHEET_NAME,
)


# ==================================================
# PAGE CONFIGURATION
# ==================================================

st.set_page_config(
    page_title="Support Studio | Customer Experience",
    page_icon="🛍️",
    layout="wide",
)


# ==================================================
# CUSTOM CSS
# ==================================================

st.markdown(
    """
    <style>
    .stApp { background:radial-gradient(circle at 8% 0%,#edf8f6 0,#f6f8fc 40%,#f6f8fc 100%); color:#182536; }
    .main .block-container { max-width:1440px; padding:1.5rem 2.2rem 3rem; color:#182536; }
    .main .block-container h1, .main .block-container h2, .main .block-container h3,
    .main .block-container p, .main .block-container label, .main .block-container span,
    .main .block-container li, .main .block-container small { color:#182536; }
    .studio-hero, .studio-hero * { color:inherit; }
    .studio-hero .studio-eyebrow { color:#83e2ce; }
    .studio-hero .studio-title { color:#f5f8fc; }
    .studio-hero .studio-subtitle { color:#c2d0df; }
    .studio-hero .studio-chip { color:#d5e8ed; }
    [data-testid="stMetric"] label, [data-testid="stMetric"] [data-testid="stMetricValue"],
    [data-testid="stMetric"] [data-testid="stMetricDelta"] { color:#182536 !important; }
    [data-testid="stSidebar"] { background:#111c2c; border-right:1px solid #26354a; }
    [data-testid="stSidebar"] * { color:#e9f0f7; }
    [data-testid="stSidebar"] input { color:#172437; }
    .studio-hero { background:linear-gradient(120deg,#142238 0%,#1d344b 62%,#174c53 100%); padding:28px 32px; border-radius:24px; color:#f5f8fc; margin:0 0 22px; box-shadow:0 18px 45px rgba(19,36,56,.12); }
    .studio-eyebrow { color:#83e2ce; font-size:12px; letter-spacing:2px; font-weight:700; text-transform:uppercase; }
    .studio-title { font-size:34px; font-weight:750; letter-spacing:-1px; margin:8px 0 4px; }
    .studio-subtitle { color:#c2d0df; font-size:15px; }
    .studio-chip { display:inline-block; border:1px solid #476073; color:#d5e8ed; border-radius:30px; padding:6px 12px; font-size:12px; margin-top:15px; }
    .stChatMessage { border:1px solid #e6ebf1; border-radius:18px; background:rgba(255,255,255,.86); padding:14px 18px; }
    div[data-testid="stChatInput"] { border:1px solid #d9e3ec; border-radius:18px; background:white; }
    div[data-testid="stMetric"] { background:white; border:1px solid #e5ebf2; padding:16px 18px; border-radius:16px; box-shadow:0 5px 18px rgba(30,50,70,.035); }
    .welcome-card { background:white; border:1px solid #e5ebf2; padding:22px; border-radius:18px; }
    .footer { text-align:center; color:#96a2b1; font-size:12px; padding-top:25px; }
    button[kind="primary"] { background:#0f9f8d; border-color:#0f9f8d; color:white !important; }
    button[kind="secondary"] { background:#ffffff; border:1px solid #dce4ed; color:#182536 !important; border-radius:12px; }
    div[data-testid="stSelectbox"] div, div[data-testid="stTextInput"] input,
    div[data-testid="stTextArea"] textarea { background:#ffffff; color:#182536 !important; }
    .stChatMessage, .stChatMessage * { color:#182536; }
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

if "show_catalog" not in st.session_state:
    # The storefront is the landing experience; customers should see products immediately.
    st.session_state.show_catalog = True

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

if "pending_order_support_context" not in st.session_state:
    st.session_state.pending_order_support_context = None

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


def extract_order_id(text):
    """Return an order ID such as ORD0009 from customer text, if present."""
    match = re.search(r"\b(ORD\d{4,})\b", (text or "").upper())
    return match.group(1) if match else ""


def handle_pending_order_support_customer_id(question):
    """
    Continue an order-related support request when the assistant previously
    asked for a customer ID. Verify the ID against the order workbook before
    creating a ticket or populating customer details.
    """
    pending = st.session_state.get("pending_order_support_context")
    if not pending:
        return None

    customer_match = re.fullmatch(r"\s*(CUST\d{3,})\s*", (question or "").upper())
    if not customer_match:
        return None

    customer_id = customer_match.group(1)
    order_id = pending.get("order_id", "")
    order = find_order(order_id, customer_id)

    if not order:
        return (
            f"Customer ID **{customer_id}** does not match order **{order_id}**. "
            "Please check the Customer ID associated with that order and try again. "
            "Your order-support request is still pending."
        )

    # Only use customer contact details from the verified matching order row.
    st.session_state.customer_id = customer_id
    st.session_state.order_id = order_id
    st.session_state.customer_name = str(order.get("customer_name") or "")
    st.session_state.customer_email = str(order.get("customer_email") or "")

    append_order_query({
        "query_id": "OQ-" + uuid.uuid4().hex[:10].upper(),
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "customer_id": customer_id,
        "order_id": order_id,
        "customer_name": st.session_state.customer_name,
        "customer_email": st.session_state.customer_email,
        "query_text": pending.get("original_question", ""),
        "query_type": "ORDER_SUPPORT_ESCALATION",
        "agent_route": "Order Agent → Human Support",
        "resolution_status": "VERIFIED",
    })

    original_question = pending.get("original_question", "")
    st.session_state.pending_order_support_context = None
    escalation = prepare_escalation(
        question=original_question,
        reason=f"Customer requested human support for order {order_id}",
        conversation_summary=(
            f"Order {order_id} was verified using customer ID {customer_id}. "
            f"Order status: {order.get('order_status', 'Unknown')}; "
            f"delivery status: {order.get('delivery_status', 'Unknown')}. "
            "Customer requested customer service for this order."
        ),
    )
    # Mark this as a verified order ticket and explicitly copy the verified
    # workbook details into both the in-memory ticket and its Excel row.
    # This prevents optional blank customer-info widgets from erasing them
    # during the next Streamlit rerun.
    verified_fields = {
        "customer_name": str(order.get("customer_name") or ""),
        "customer_email": str(order.get("customer_email") or ""),
        "customer_id": customer_id,
        "order_id": order_id,
        "ticket_type": "Order & Delivery",
        "customer_contact_status": (
            "CONTACT_AVAILABLE"
            if re.fullmatch(
                r"[^@\\s]+@[^@\\s]+\\.[^@\\s]+",
                str(order.get("customer_email") or ""),
            )
            else "NEEDS_CUSTOMER_INFO"
        ),
    }
    escalation.update(verified_fields)
    escalation["verified_order_support"] = True
    st.session_state.pending_escalation = escalation
    update_escalation_record(
        escalation["escalation_id"],
        **verified_fields,
    )

    return (
        f"Thanks. I verified **{order_id}** with Customer ID **{customer_id}**.\n\n"
        f"**Customer:** {st.session_state.customer_name or 'Name not available'}  \n"
        f"**Order status:** {order.get('order_status', 'Not available')}  \n"
        f"**Delivery status:** {order.get('delivery_status', 'Not available')}  \n\n"
        "Your order-related support request is ready. Review the ticket below; "
        "it will only be emailed when you choose **Send support request**.\n\n"
        f"**Request ID: {escalation['escalation_id']}**"
    )


def handle_human_support_request(question):
    """Intercept natural-language requests to contact customer support."""
    normalized = question.lower().strip()

    support_request_phrases = (
        "talk to customer support",
        "take me to customer support",
        "take me to customer service",
        "take to customer service",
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

    detected_order_id = extract_order_id(question)
    if detected_order_id:
        st.session_state.order_id = detected_order_id
        st.session_state.pending_order_support_context = {
            "order_id": detected_order_id,
            "original_question": question,
        }
        return (
            f"I can connect you with customer service for order **{detected_order_id}**. "
            "To verify the order and attach the correct customer details, please enter "
            "the Customer ID associated with this order (for example, CUST1001)."
        )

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

    pending_ticket_for_contact = st.session_state.get("pending_escalation")
    if pending_ticket_for_contact and pending_ticket_for_contact.get("verified_order_support"):
        st.info("Customer details were verified against the order record and are locked for this ticket.")
        st.markdown(
            f"**Customer:** {pending_ticket_for_contact.get('customer_name') or 'Not available'}  \\n"
            f"**Email:** {pending_ticket_for_contact.get('customer_email') or 'Not available'}  \\n"
            f"**Customer ID:** {pending_ticket_for_contact.get('customer_id') or 'Not available'}  \\n"
            f"**Order ID:** {pending_ticket_for_contact.get('order_id') or 'Not available'}"
        )
        # Keep verified values authoritative in session state.
        st.session_state.customer_name = pending_ticket_for_contact.get("customer_name", "")
        st.session_state.customer_email = pending_ticket_for_contact.get("customer_email", "")
        st.session_state.customer_id = pending_ticket_for_contact.get("customer_id", "")
        st.session_state.order_id = pending_ticket_for_contact.get("order_id", "")
    else:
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
    if pending_ticket and pending_ticket.get("verified_order_support"):
        # Verified order-support fields are sourced from the matched order row.
        # Do not overwrite them with stale optional-input widget values.
        changed_fields = {
            "customer_name": pending_ticket.get("customer_name", ""),
            "customer_email": pending_ticket.get("customer_email", ""),
            "customer_id": pending_ticket.get("customer_id", ""),
            "order_id": pending_ticket.get("order_id", ""),
            "ticket_type": "Order & Delivery",
            "customer_contact_status": pending_ticket.get(
                "customer_contact_status", "NEEDS_CUSTOMER_INFO"
            ),
        }
        update_escalation_record(
            pending_ticket["escalation_id"],
            **changed_fields,
        )
    elif pending_ticket:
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
    <div class="studio-hero">
      <div class="studio-eyebrow">Customer experience workspace</div>
      <div class="studio-title">Support Studio</div>
      <div class="studio-subtitle">Shop, track orders, manage your cart, and get intelligent support in one connected experience.</div>
      <div class="studio-chip">● AI support &nbsp; · &nbsp; Order + FAQ knowledge connected</div>
    </div>
    """,
    unsafe_allow_html=True,
)
hero_m1, hero_m2, hero_m3 = st.columns(3)
hero_summary = get_current_cart_summary()
hero_m1.metric("Cart items", hero_summary["item_count"])
hero_m2.metric("Cart value", f"₹{hero_summary['total']:,.2f}")
hero_m3.metric("Support channel", "AI + Human")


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
            st.session_state.show_catalog = True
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


def is_cart_related_question(text):
    normalized = text.lower()
    cart_terms = (
        "cart", "basket", "add to", "remove from", "clear my", "empty my",
        "update quantity", "change quantity", "set quantity", "items in",
    )
    return any(term in normalized for term in cart_terms)


# ==================================================
# PROCESS CUSTOMER QUESTION
# ==================================================

if question:
    # Streamlit reruns can make rapid repeated submissions easy during a slow
    # response. Ignore the exact same prompt if it arrives again within 2.5 s.
    import time
    _now = time.monotonic()
    _last_question = st.session_state.get("_last_customer_question", "")
    _last_question_at = st.session_state.get("_last_customer_question_at", 0.0)
    if question.strip().casefold() == _last_question and _now - _last_question_at < 2.5:
        question = None
    else:
        st.session_state["_last_customer_question"] = question.strip().casefold()
        st.session_state["_last_customer_question_at"] = _now

if question:
    browse_query = any(phrase in question.lower() for phrase in (
        "show all products", "show products", "list products", "available products",
        "browse products", "product catalog", "show me products", "what can i buy",
        "show all available products",
    ))
    if browse_query:
        st.session_state.show_catalog = True

    st.session_state.messages.append(
        {
            "role": "user",
            "content": question,
        }
    )

    with st.chat_message("user"):
        st.markdown(question)

    # Deterministically capture an order-related human-support request before
    # any LLM routing. This covers natural phrasing such as
    # "take customer service related to my order ORD0009".
    detected_order_id = extract_order_id(question)
    lower_intent = question.lower()
    order_support_intent = detected_order_id and any(
        phrase in lower_intent
        for phrase in (
            "customer service", "customer support", "customer care",
            "human support", "support team", "support representative",
            "talk to support", "speak to support", "contact support",
            "contact customer", "take customer service", "take me to",
            "help with my order", "order issue", "order complaint",
        )
    )
    if order_support_intent:
        st.session_state.order_id = detected_order_id
        st.session_state.pending_order_support_context = {
            "order_id": detected_order_id,
            "original_question": question,
        }

    with st.chat_message("assistant"):

        processing_label = (
            "Updating your cart..."
            if is_cart_related_question(question)
            else "Finding the best answer..."
        )
        with st.spinner(processing_label):

            try:
                workflow_label = "Managing Agent → Specialized Agent"

                # If this is the Customer ID requested in the previous order-support
                # turn, verify it against the order and continue the same request.
                assistant_message = handle_pending_order_support_customer_id(question)

                # Order-related support must start a verified order-support
                # flow, not be sent to the generic FAQ/Managing Agent.
                if assistant_message is None and order_support_intent:
                    assistant_message = (
                        f"I can connect you with customer service for order **{detected_order_id}**. "
                        "To verify the order and attach the correct customer details, please enter "
                        "the Customer ID associated with this order."
                    )
                    workflow_label = "Order Agent → Order Verification → Human Support"

                # Explicit human-support request creates a reviewed ticket.
                if assistant_message is None:
                    assistant_message = handle_human_support_request(question)
                if assistant_message is not None:
                    workflow_label = "Human Support → Escalation Ticket → Customer Approval"

                # Explicit cart intents use the Order Agent's own cart tool directly.
                # This avoids two LLM calls for deterministic local cart operations,
                # while retaining the Order Agent's cart logic and Cart_Queries.xlsx log.
                if assistant_message is None and is_cart_related_question(question):
                    assistant_message = str(process_customer_cart_request(question)).strip()
                    workflow_label = "Order Agent → Manage Customer Cart Tool → Cart Query Log"

                # Product browsing renders the catalog directly from workbook data.
                if assistant_message is None:
                    assistant_message = handle_product_browse(question)
                    if assistant_message is not None:
                        workflow_label = "Product Catalog → Product Details Workbook"

                # Remaining order/support questions use agent routing.
                if assistant_message is None:
                    assistant_message = str(ask_managing_agent(question)).strip()
                    lower_question = question.lower()
                    if any(term in lower_question for term in ("order", "tracking", "product", "price", "stock", "sku")):
                        workflow_label = "Managing Agent → Order Agent → Order/Product Workbook"
                    else:
                        workflow_label = "Managing Agent → Support Agent → FAQ Knowledge"
                    assistant_message = maybe_prepare_unresolved_escalation(question, assistant_message)

            except Exception as error:

                assistant_message = (
                    "Sorry, I couldn't process your request "
                    "right now. Please try again.\n\n"
                    f"Error details: {error}"
                )

        st.markdown(assistant_message)
        if "workflow_label" in locals():
            st.caption(f"Workflow: {workflow_label}")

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
# IMMERSIVE PRODUCT CATALOG
# ==================================================
if st.session_state.get("show_catalog"):
    st.divider()
    catalog_title_col, catalog_close_col = st.columns([5, 1])
    with catalog_title_col:
        st.markdown("## Discover the store")
        st.caption("Explore the catalog, check availability, and add an item. Cart changes are processed by the Order Agent.")
    with catalog_close_col:
        if st.button("Hide catalog", key="hide_catalog"):
            st.session_state.show_catalog = False
            st.rerun()
    catalog_products = [p for p in read_products() if int(p.get("stock_quantity", 0) or 0) > 0]
    search_col, category_col = st.columns([2, 1])
    with search_col:
        catalog_search = st.text_input("Search products", placeholder="Search name, brand, or category", key="catalog_search")
    categories = sorted({str(p.get("category", "Other") or "Other") for p in catalog_products})
    with category_col:
        catalog_category = st.selectbox("Category", ["All categories", *categories], key="catalog_category")
    visible_products = catalog_products
    if catalog_search.strip():
        needle = catalog_search.strip().lower()
        visible_products = [p for p in visible_products if needle in str(p.get("product_name", "")).lower() or needle in str(p.get("brand", "")).lower() or needle in str(p.get("category", "")).lower()]
    if catalog_category != "All categories":
        visible_products = [p for p in visible_products if str(p.get("category", "Other") or "Other") == catalog_category]
    st.caption(f"Showing {len(visible_products)} in-stock products")
    if not visible_products:
        st.info("No products match this search. Try another keyword or category.")
    for row_start in range(0, len(visible_products), 3):
        product_columns = st.columns(3, gap="medium")
        for product_column, product in zip(product_columns, visible_products[row_start:row_start + 3]):
            with product_column:
                with st.container(border=True):
                    st.caption(str(product.get("category", "Product") or "Product").upper())
                    st.subheader(str(product.get("product_name", "Unnamed product")))
                    st.write(str(product.get("brand", "")))
                    st.markdown(f"### ₹{float(product.get('price', 0) or 0):,.2f}")
                    st.caption(f"{int(product.get('stock_quantity', 0) or 0)} in stock · SKU {product.get('product_id', '')}")
                    description = str(product.get("description", "") or "")
                    if description:
                        st.write(description[:160] + ("…" if len(description) > 160 else ""))
                    if st.button("Add to cart", key=f"catalog_add_{product.get('product_id')}", type="primary", use_container_width=True):
                        st.session_state.pending_question = f"Add 1 {product.get('product_name')} to my cart"
                        st.rerun()
                    if st.button("Ask about this product", key=f"catalog_ask_{product.get('product_id')}", use_container_width=True):
                        st.session_state.pending_question = f"Tell me about {product.get('product_name')}"
                        st.rerun()


# ==================================================
# FOOTER
# ==================================================

st.markdown(
    """
    <div class="footer">
        Support Studio · Ecommerce Customer Experience
    </div>
    """,
    unsafe_allow_html=True,
)

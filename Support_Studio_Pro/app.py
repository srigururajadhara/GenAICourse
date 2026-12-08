from datetime import datetime
import re
import uuid
from pathlib import Path

import streamlit as st

from src.config import has_live_openai_key, has_smtp_config
from src.utils.cart_utils import get_cart_summary
from src.utils.escalation_utils import (
    build_escalation_email_preview,
    is_explicit_human_request,
    classify_ticket_type,
    log_escalation,
    send_escalation_email,
    update_escalation_record,
)
from src.utils.excel_utils import (
    append_order_query,
    get_customer_profiles,
    get_orders_for_customer,
    read_products,
)
from src.utils.managing_chat_utils import ask_managing_agent_detailed


# ==================================================
# PAGE CONFIG & DESIGN SYSTEM (NORDIC SLATE + TEAL)
# ==================================================

st.set_page_config(
    page_title="Support Studio Pro | Customer Experience",
    page_icon="🛍️",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
    .stApp {
        background: radial-gradient(circle at 6% 0%, #e6f6f3 0%, #f4f7fa 38%, #f4f7fa 100%);
        color: #0f172a;
    }
    .main .block-container {
        max-width: 1480px;
        padding: 1.4rem 2rem 3rem;
        color: #0f172a;
    }
    .main .block-container h1, .main .block-container h2, .main .block-container h3,
    .main .block-container p, .main .block-container label, .main .block-container span,
    .main .block-container li, .main .block-container small {
        color: #0f172a;
    }
    [data-testid="stSidebar"] {
        background: #0f1e33;
        border-right: 1px solid #1e324d;
    }
    [data-testid="stSidebar"] * {
        color: #e2ecf6;
    }
    [data-testid="stSidebar"] button,
    [data-testid="stSidebar"] button * {
        color: #0f172a !important;
    }
    [data-testid="stSidebar"] button[kind="primary"],
    [data-testid="stSidebar"] button[kind="primary"] * {
        color: #ffffff !important;
    }
    [data-testid="stSidebar"] input, [data-testid="stSidebar"] [data-baseweb="select"] * {
        color: #0f172a !important;
    }
    .hero-banner {
        background: linear-gradient(125deg, #0f1e33 0%, #17344d 58%, #0d6e68 100%);
        padding: 26px 32px;
        border-radius: 22px;
        margin-bottom: 18px;
        box-shadow: 0 16px 38px rgba(15, 30, 51, 0.14);
        border: 1px solid rgba(255, 255, 255, 0.08);
    }
    .hero-eyebrow {
        color: #5eead4 !important;
        font-size: 11px;
        font-weight: 800;
        letter-spacing: 2.2px;
        text-transform: uppercase;
    }
    .hero-title {
        color: #f8fafc !important;
        font-size: 32px;
        font-weight: 800;
        letter-spacing: -0.8px;
        margin: 6px 0 4px;
    }
    .hero-subtitle {
        color: #cbd5e1 !important;
        font-size: 14.5px;
        margin-bottom: 14px;
    }
    .hero-pill-row {
        display: flex;
        flex-wrap: wrap;
        gap: 8px;
    }
    .hero-pill {
        display: inline-block;
        padding: 5px 12px;
        border-radius: 999px;
        font-size: 12px;
        font-weight: 600;
        background: rgba(255, 255, 255, 0.1);
        border: 1px solid rgba(255, 255, 255, 0.18);
        color: #e2f5f2 !important;
    }
    div[data-testid="stMetric"] {
        background: #ffffff;
        border: 1px solid #e2e8f0;
        border-radius: 16px;
        padding: 14px 18px;
        box-shadow: 0 4px 16px rgba(15, 23, 42, 0.04);
    }
    [data-testid="stMetric"] label, [data-testid="stMetric"] [data-testid="stMetricValue"] {
        color: #0f172a !important;
    }
    .trace-bar {
        display: flex;
        flex-wrap: wrap;
        gap: 6px;
        margin-top: 8px;
        padding-top: 8px;
        border-top: 1px dashed #e2e8f0;
    }
    .trace-pill {
        display: inline-block;
        padding: 3px 9px;
        border-radius: 999px;
        font-size: 11px;
        font-weight: 700;
        background: #f1f5f9;
        color: #334155 !important;
        border: 1px solid #cbd5e1;
    }
    .trace-pill-order {
        background: #e6f7f5;
        color: #0f766e !important;
        border-color: #99f6e4;
    }
    .trace-pill-support {
        background: #eff6ff;
        color: #1d4ed8 !important;
        border-color: #bfdbfe;
    }
    .trace-pill-esc {
        background: #fef3c7;
        color: #b45309 !important;
        border-color: #fde68a;
    }
    .stChatMessage {
        background: #ffffff;
        border: 1px solid #e2e8f0;
        border-radius: 16px;
        padding: 12px 16px;
        box-shadow: 0 2px 10px rgba(15, 23, 42, 0.03);
    }
    button[kind="primary"] {
        background: #0d9488 !important;
        border-color: #0d9488 !important;
        color: #ffffff !important;
        border-radius: 10px;
    }
    button[kind="secondary"] {
        background: #ffffff !important;
        border: 1px solid #cbd5e1 !important;
        color: #0f172a !important;
        border-radius: 10px;
    }
    .panel-card {
        background: #ffffff;
        border: 1px solid #e2e8f0;
        border-radius: 16px;
        padding: 16px;
        margin-bottom: 12px;
    }
    .footer-note {
        text-align: center;
        color: #64748b !important;
        font-size: 12px;
        padding-top: 24px;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


# ==================================================
# SESSION STATE INITIALIZATION
# ==================================================

profiles = get_customer_profiles()
default_profile = next((p for p in profiles if p["customer_id"] == "CUST1002"), profiles[0] if profiles else {
    "customer_id": "CUST1002", "customer_name": "Ananya Iyer", "customer_email": "ananya.iyer@example.com", "order_count": 0
})

defaults = {
    "messages": [],
    "pending_question": None,
    "cart": {},
    "promo_code": "",
    "cart_id": "CART-" + uuid.uuid4().hex[:10].upper(),
    "customer_id": default_profile["customer_id"],
    "customer_name": default_profile["customer_name"],
    "customer_email": default_profile["customer_email"],
    "order_id": (get_orders_for_customer(default_profile["customer_id"])[0]["order_id"] if get_orders_for_customer(default_profile["customer_id"]) else ""),
    "pending_escalation": None,
    "force_local_engine": not has_live_openai_key(),
    "inspected_product_id": None,
}
for k, v in defaults.items():
    if k not in st.session_state:
        st.session_state[k] = v


# ==================================================
# ESCALATION HELPERS (CUSTOMER-APPROVED WORKFLOW)
# ==================================================

def prepare_escalation(question: str, reason: str, conversation_summary: str = "") -> dict:
    customer_name = st.session_state.get("customer_name", "").strip()
    customer_email = st.session_state.get("customer_email", "").strip()
    customer_id = st.session_state.get("customer_id", "").strip()
    order_id = st.session_state.get("order_id", "").strip()
    ord_match = re.search(r"\b(ORD\d{3,6})\b", str(question or ""), re.IGNORECASE)
    if ord_match:
        order_id = ord_match.group(1).upper()
        st.session_state["order_id"] = order_id
    elif not order_id and customer_id:
        cust_orders_list = get_orders_for_customer(customer_id)
        if cust_orders_list and "order" in str(question or "").lower():
            order_id = str(cust_orders_list[0].get("order_id", "")).strip()
            st.session_state["order_id"] = order_id
    ticket_type = classify_ticket_type(question)

    email_valid = bool(re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", customer_email))
    contact_status = "CONTACT_AVAILABLE" if email_valid else "NEEDS_CUSTOMER_INFO"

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
        customer_contact_status=contact_status,
    )
    escalation = {
        "escalation_id": escalation_id,
        "customer_name": customer_name,
        "customer_email": customer_email,
        "customer_id": customer_id,
        "order_id": order_id,
        "ticket_type": ticket_type,
        "customer_contact_status": contact_status,
        "customer_query": question,
        "escalation_reason": reason,
        "conversation_summary": conversation_summary,
    }
    if order_id or "order" in str(question or "").lower():
        append_order_query({
            "query_id": "OQ-" + uuid.uuid4().hex[:10].upper(),
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "customer_id": customer_id,
            "order_id": order_id,
            "query_text": question,
            "query_type": "ORDER_ESCALATION",
            "agent_route": "Escalation Utility",
            "resolution_status": f"ESCALATED ({escalation_id})",
        })

    st.session_state.pending_escalation = escalation
    return escalation


def render_trace_pills(trace: dict):
    if not trace:
        return
    route = trace.get("route", "ORDER")
    route_cls = "trace-pill-order" if route == "ORDER" else ("trace-pill-esc" if route == "ESCALATION" else "trace-pill-support")
    tools = " · ".join(trace.get("tools_used", []))
    latency = trace.get("latency_ms", 0)
    engine = trace.get("engine_mode", "Local Engine")
    st.markdown(
        f'<div class="trace-bar">'
        f'<span class="trace-pill {route_cls}">Route: {route}</span>'
        f'<span class="trace-pill">Agent: {trace.get("agent_name", "Managing Agent")}</span>'
        f'<span class="trace-pill">Tools: {tools}</span>'
        f'<span class="trace-pill">{engine} · {latency} ms</span>'
        f'</div>',
        unsafe_allow_html=True,
    )


def render_escalation_approval_card():
    esc = st.session_state.get("pending_escalation")
    if not esc:
        return
    preview = build_escalation_email_preview(esc)
    with st.container(border=True):
        st.markdown(f"### 🎫 Escalation Approval Required — `{esc['escalation_id']}`")
        st.caption("Review the ticket and email preview below. No email is sent until you explicitly approve.")
        c1, c2 = st.columns(2)
        c1.markdown(
            f"- **Ticket Type:** {esc['ticket_type']}\n"
            f"- **Customer:** {esc['customer_name'] or 'Not provided'} (`{esc['customer_id'] or '—'}`)\n"
            f"- **Email:** {esc['customer_email'] or 'Not provided'}"
        )
        c2.markdown(
            f"- **Order ID:** `{esc['order_id'] or '—'}`\n"
            f"- **Contact Status:** `{esc['customer_contact_status']}`\n"
            f"- **Reason:** {esc['escalation_reason']}"
        )
        with st.expander("Preview outgoing support email", expanded=False):
            st.markdown(f"**To:** `{preview['to']}`  \n**Subject:** `{preview['subject']}`")
            st.code(preview["body"], language="text")

        b1, b2, b3 = st.columns([1.2, 1.2, 1])
        with b1:
            if st.button("✅ Approve & Send Support Email", type="primary", use_container_width=True, key="btn_approve_esc"):
                update_escalation_record(esc["escalation_id"], approval_status="APPROVED")
                try:
                    send_escalation_email(esc)
                    update_escalation_record(esc["escalation_id"], email_status="SENT")
                    msg = f"Escalation **`{esc['escalation_id']}`** was approved and emailed to the support team."
                except Exception as exc:
                    update_escalation_record(esc["escalation_id"], email_status="LOGGED_NO_SMTP")
                    msg = (
                        f"Escalation **`{esc['escalation_id']}`** was approved and saved to `Escalation_Log.xlsx` "
                        f"for the Support Command Center. *(SMTP email skipped: {exc})*"
                    )
                st.session_state.messages.append({
                    "role": "assistant",
                    "content": msg,
                    "trace": {"route": "ESCALATION", "agent_name": "Escalation Utility", "tools_used": ["Escalation_Log.xlsx", "SMTP"], "latency_ms": 12, "engine_mode": "Human-in-the-Loop"},
                })
                st.session_state.pending_escalation = None
                st.rerun()
        with b2:
            if st.button("📋 Log Ticket Without Email", use_container_width=True, key="btn_log_only_esc"):
                update_escalation_record(esc["escalation_id"], approval_status="APPROVED", email_status="SKIPPED_BY_USER")
                st.session_state.messages.append({
                    "role": "assistant",
                    "content": f"Ticket **`{esc['escalation_id']}`** is approved and queued in the Support Command Center (no email sent).",
                    "trace": {"route": "ESCALATION", "agent_name": "Escalation Utility", "tools_used": ["Escalation_Log.xlsx"], "latency_ms": 8, "engine_mode": "Human-in-the-Loop"},
                })
                st.session_state.pending_escalation = None
                st.rerun()
        with b3:
            if st.button("❌ Cancel Request", use_container_width=True, key="btn_cancel_esc"):
                update_escalation_record(esc["escalation_id"], approval_status="REJECTED", email_status="NOT_SENT", resolution_status="CANCELLED")
                st.session_state.messages.append({
                    "role": "assistant",
                    "content": f"Escalation `{esc['escalation_id']}` was cancelled. No email was sent.",
                    "trace": {"route": "ESCALATION", "agent_name": "Escalation Utility", "tools_used": ["Escalation_Log.xlsx"], "latency_ms": 5, "engine_mode": "Human-in-the-Loop"},
                })
                st.session_state.pending_escalation = None
                st.rerun()


# ==================================================
# SIDEBAR: CUSTOMER SESSION & ENGINE CONTROLS
# ==================================================

with st.sidebar:
    st.markdown("## 🛍️ Support Studio Pro")
    st.caption("Multi-Agent E-Commerce Workspace")
    st.divider()

    st.markdown("### 👤 Active Customer Profile")
    profile_labels = [f"{p['customer_id']} · {p['customer_name']} ({p['order_count']} orders)" for p in profiles]
    profile_ids = [p["customer_id"] for p in profiles]
    cur_idx = profile_ids.index(st.session_state.customer_id) if st.session_state.customer_id in profile_ids else 0
    selected_label = st.selectbox("Switch demo customer", profile_labels, index=cur_idx, key="sidebar_profile_select")
    selected_profile = profiles[profile_labels.index(selected_label)]

    if "sb_name" not in st.session_state:
        st.session_state.sb_name = st.session_state.customer_name
    if "sb_email" not in st.session_state:
        st.session_state.sb_email = st.session_state.customer_email
    if "sb_order" not in st.session_state:
        st.session_state.sb_order = st.session_state.order_id

    if selected_profile["customer_id"] != st.session_state.customer_id:
        cust_orders = get_orders_for_customer(selected_profile["customer_id"])
        new_order_id = str(cust_orders[0]["order_id"]).strip() if cust_orders else ""
        st.session_state.customer_id = selected_profile["customer_id"]
        st.session_state.customer_name = selected_profile["customer_name"]
        st.session_state.customer_email = selected_profile["customer_email"]
        st.session_state.order_id = new_order_id
        st.session_state.sb_name = selected_profile["customer_name"]
        st.session_state.sb_email = selected_profile["customer_email"]
        st.session_state.sb_order = new_order_id
        st.rerun()

    st.session_state.customer_name = st.text_input("Name", key="sb_name").strip()
    st.session_state.customer_email = st.text_input("Email", key="sb_email").strip()
    st.session_state.order_id = st.text_input("Active Order ID (optional)", placeholder="e.g., ORD0001", key="sb_order").strip()

    pending_esc = st.session_state.get("pending_escalation")
    if pending_esc:
        email_ok = bool(re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", st.session_state.customer_email))
        c_status = "CONTACT_AVAILABLE" if email_ok else "NEEDS_CUSTOMER_INFO"
        updates = {
            "customer_name": st.session_state.customer_name,
            "customer_email": st.session_state.customer_email,
            "customer_id": st.session_state.customer_id,
            "order_id": st.session_state.order_id,
            "customer_contact_status": c_status,
        }
        if any(pending_esc.get(k, "") != v for k, v in updates.items()):
            update_escalation_record(pending_esc["escalation_id"], **updates)
            pending_esc.update(updates)

    st.divider()
    st.markdown("### ⚙️ Agent Execution Engine")
    live_ready = has_live_openai_key()
    if live_ready:
        mode = st.radio("Routing Engine", ["CrewAI Live (OpenAI)", "Local Deterministic"], index=0 if not st.session_state.force_local_engine else 1)
        st.session_state.force_local_engine = (mode == "Local Deterministic")
    else:
        st.session_state.force_local_engine = True
        st.info("Running in **Local Deterministic Mode** (add `OPENAI_API_KEY` in `.env` to enable live CrewAI + GPT-4o-mini).")

    st.caption(f"SMTP Email: {'✅ Configured' if has_smtp_config() else '⚠️ Preview-only (set .env)'}")
    st.divider()
    if st.button("🗑️ Reset Conversation", use_container_width=True):
        st.session_state.messages = []
        st.session_state.pending_escalation = None
        st.rerun()


# ==================================================
# HERO HEADER & SESSION KPIs
# ==================================================

cart_summary = get_cart_summary(st.session_state.cart, st.session_state.promo_code)
customer_orders = get_orders_for_customer(st.session_state.customer_id)
active_engine_label = "CrewAI Live (OpenAI)" if (has_live_openai_key() and not st.session_state.force_local_engine) else "Local Deterministic Engine"

st.markdown(
    f"""
    <div class="hero-banner">
      <div class="hero-eyebrow">Multi-Agent E-Commerce Experience</div>
      <div class="hero-title">Support Studio Pro</div>
      <div class="hero-subtitle">Unified storefront, intelligent Order & Policy agents, live cart & order state, and human-approved escalation tickets.</div>
      <div class="hero-pill-row">
        <span class="hero-pill">● Managing Agent → Order / Support</span>
        <span class="hero-pill">Customer: {st.session_state.customer_name} ({st.session_state.customer_id})</span>
        <span class="hero-pill">Engine: {active_engine_label}</span>
        <span class="hero-pill">Promos: WELCOME10 · STUDIO15</span>
      </div>
    </div>
    """,
    unsafe_allow_html=True,
)

k1, k2, k3, k4 = st.columns(4)
k1.metric("Cart Items", cart_summary["item_count"])
k2.metric("Cart Total", f"₹{cart_summary['total']:,.2f}", delta=f"-₹{cart_summary['discount']:,.2f} promo" if cart_summary["discount"] > 0 else None)
k3.metric("Customer Orders", len(customer_orders))
k4.metric("Support Mode", "AI + Human Desk")


# ==================================================
# 4-USE-CASE QUICK LAUNCHER BAR
# ==================================================

sample_order_id = customer_orders[0]["order_id"] if customer_orders else "ORD0001"
q1, q2, q3, q4 = st.columns(4)
if q1.button("🛒 Add Wireless Mouse to Cart", use_container_width=True):
    st.session_state.pending_question = "Add 1 Wireless Mouse to my cart"
    st.rerun()
if q2.button(f"📦 Track Order {sample_order_id}", use_container_width=True):
    st.session_state.order_id = sample_order_id
    st.session_state.pending_question = f"Check the status of my order {sample_order_id} for {st.session_state.customer_id}"
    st.rerun()
if q3.button("↩️ Return & Refund Policy", use_container_width=True):
    st.session_state.pending_question = "What is your return and refund policy?"
    st.rerun()
if q4.button("🎧 Escalate to Human Agent", use_container_width=True):
    st.session_state.order_id = sample_order_id
    st.session_state.pending_question = f"I need to speak to a human support agent regarding order {sample_order_id}"
    st.rerun()


# ==================================================
# MAIN TWO-COLUMN WORKSPACE
# ==================================================

main_col, side_col = st.columns([1.65, 1.0], gap="large")

with main_col:
    tab_chat, tab_catalog = st.tabs(["💬 AI Concierge", "🛍️ Product Studio"])

    # ---------------- TAB 1: AI CONCIERGE ----------------
    with tab_chat:
        if not st.session_state.messages:
            st.info(
                "Ask about any product, add/update cart items, apply promo codes (`WELCOME10` / `STUDIO15`), "
                "track an order, check store policies, or request a human support specialist."
            )

        for msg in st.session_state.messages:
            with st.chat_message(msg["role"]):
                st.markdown(msg["content"])
                if msg["role"] == "assistant" and msg.get("trace"):
                    render_trace_pills(msg["trace"])

        render_escalation_approval_card()

        pending_prompt = st.session_state.get("_active_prompt")
        if not pending_prompt and st.session_state.pending_question:
            pending_prompt = st.session_state.pending_question
            st.session_state.pending_question = None

        if pending_prompt:
            st.session_state["_active_prompt"] = None
            st.session_state.messages.append({"role": "user", "content": pending_prompt})
            with st.chat_message("user"):
                st.markdown(pending_prompt)

            with st.chat_message("assistant"):
                with st.spinner("Routing through Managing Agent..."):
                    if is_explicit_human_request(pending_prompt):
                        esc = prepare_escalation(
                            question=pending_prompt,
                            reason="Customer explicitly requested human support",
                            conversation_summary=f"Customer {st.session_state.customer_id} requested human escalation in chat.",
                        )
                        reply = (
                            f"I have prepared escalation ticket **`{esc['escalation_id']}`** for our human support desk.\n\n"
                            "Please review the ticket & email preview below and click **Approve & Send Support Email** or **Cancel**."
                        )
                        trace = {
                            "route": "ESCALATION",
                            "agent_name": "Escalation Utility",
                            "tools_used": ["Escalation_Log.xlsx", "Customer Approval"],
                            "latency_ms": 10,
                            "engine_mode": "Human-in-the-Loop",
                        }
                    else:
                        result = ask_managing_agent_detailed(
                            pending_prompt,
                            customer_id=st.session_state.customer_id,
                            order_id=st.session_state.order_id,
                            force_local=st.session_state.force_local_engine,
                        )
                        reply = result["answer"]
                        trace = result
                        if result.get("unresolved_hint") and not st.session_state.get("pending_escalation"):
                            esc = prepare_escalation(
                                question=pending_prompt,
                                reason="Automated agent could not resolve from catalog/FAQ",
                                conversation_summary=reply[:600],
                            )
                            reply += (
                                f"\n\n---\nI've prepared support ticket **`{esc['escalation_id']}`** so our team can help you directly. "
                                "Review and approve below if you'd like to send it."
                            )

                st.markdown(reply)
                render_trace_pills(trace)

            st.session_state.messages.append({"role": "assistant", "content": reply, "trace": trace})
            st.rerun()

    # ---------------- TAB 2: PRODUCT STUDIO ----------------
    with tab_catalog:
        products = read_products()
        f_col1, f_col2, f_col3 = st.columns([2, 1.2, 1])
        search_q = f_col1.text_input("Search catalog", placeholder="Name, brand, SKU, or spec...", key="cat_search")
        categories = sorted({str(p.get("category", "Other")) for p in products})
        sel_cat = f_col2.selectbox("Category", ["All", *categories], key="cat_filter")
        in_stock_only = f_col3.checkbox("In stock only", value=True, key="cat_stock_only")

        filtered_products = products
        if in_stock_only:
            filtered_products = [p for p in filtered_products if int(p.get("stock_quantity", 0) or 0) > 0]
        if sel_cat != "All":
            filtered_products = [p for p in filtered_products if str(p.get("category", "")) == sel_cat]
        if search_q.strip():
            needle = search_q.strip().lower()
            filtered_products = [
                p for p in filtered_products
                if needle in f"{p.get('product_name', '')} {p.get('brand', '')} {p.get('product_id', '')} {p.get('specifications', '')}".lower()
            ]

        st.caption(f"Showing {len(filtered_products)} product(s) · All cart actions route through Managing Agent → Order Agent.")

        if st.session_state.inspected_product_id:
            inspected = next((p for p in products if p["product_id"] == st.session_state.inspected_product_id), None)
            if inspected:
                with st.container(border=True):
                    ic1, ic2 = st.columns([4, 1])
                    ic1.markdown(f"### 🔍 {inspected['product_name']} (`{inspected['product_id']}`)")
                    if ic2.button("Close", key="close_inspect"):
                        st.session_state.inspected_product_id = None
                        st.rerun()
                    st.markdown(
                        f"**Brand:** {inspected['brand']} · **Category:** {inspected['category']} · **Warranty:** {inspected['warranty_months']} months  \n"
                        f"**Specifications:** {inspected['specifications']}  \n"
                        f"**Compatibility:** {inspected['compatibility']}  \n"
                        f"**Price:** ₹{float(inspected['price']):,.2f} · **Stock:** {inspected['stock_quantity']} ({inspected['stock_status']})"
                    )

        for idx in range(0, len(filtered_products), 2):
            cols = st.columns(2, gap="medium")
            for col, p in zip(cols, filtered_products[idx:idx + 2]):
                with col:
                    with st.container(border=True):
                        stock = int(p.get("stock_quantity", 0) or 0)
                        st.caption(f"{str(p.get('category', '')).upper()} · {p.get('brand', '')} · `{p.get('product_id', '')}`")
                        st.markdown(f"#### {p.get('product_name', '')}")
                        st.markdown(f"**₹{float(p.get('price', 0)):,.2f}** &nbsp;·&nbsp; {'🟢 ' + str(stock) + ' in stock' if stock > 0 else '🔴 Out of stock'}")
                        st.caption(f"{p.get('specifications', '')} · {p.get('warranty_months', 12)}m warranty")
                        with st.container(horizontal=True):
                            qty = st.number_input("Qty", min_value=1, max_value=max(1, stock), value=1, label_visibility="collapsed", key=f"qty_{p['product_id']}")
                            if st.button("Add to Cart", type="primary", disabled=stock <= 0, key=f"add_{p['product_id']}"):
                                st.session_state.pending_question = f"Add {int(qty)} {p['product_name']} to my cart"
                                st.rerun()
                            if st.button("Inspect", key=f"insp_{p['product_id']}"):
                                st.session_state.inspected_product_id = p["product_id"]
                                st.rerun()


# ==================================================
# RIGHT COLUMN: LIVE STORE STATE (CART + ORDERS)
# ==================================================

with side_col:
    st.markdown("### 🧾 Live Store State")

    # Live Cart Panel
    with st.container(border=True):
        st.markdown("#### 🛒 Active Cart")
        if not cart_summary["items"]:
            st.caption("Your cart is empty. Add items from the Product Studio or chat.")
        else:
            for item in cart_summary["items"]:
                ic1, ic2, ic3 = st.columns([2.2, 1.1, 0.7])
                ic1.markdown(f"**{item['product_name']}**  \n`{item['product_id']}` · ₹{item['price']:,.0f} × {item['quantity']}")
                ic2.markdown(f"**₹{item['price'] * item['quantity']:,.2f}**")
                if ic3.button("✕", key=f"rm_{item['product_id']}", help="Remove via Order Agent"):
                    st.session_state.pending_question = f"Remove {item['product_name']} from my cart"
                    st.rerun()

            st.divider()
            st.markdown(f"**Subtotal:** ₹{cart_summary['subtotal']:,.2f}")
            if cart_summary["discount"] > 0:
                st.markdown(f"**Promo ({cart_summary['promo_code']}):** -₹{cart_summary['discount']:,.2f}")
            st.markdown(f"### Total: ₹{cart_summary['total']:,.2f}")

            pc1, pc2 = st.columns([1.8, 1])
            promo_input = pc1.text_input("Promo code", value=st.session_state.promo_code, placeholder="WELCOME10 / STUDIO15", label_visibility="collapsed", key="promo_box")
            if pc2.button("Apply", use_container_width=True, key="btn_apply_promo"):
                if promo_input.strip():
                    st.session_state.pending_question = f"Apply promo code {promo_input.strip()}"
                    st.rerun()

            cc1, cc2 = st.columns(2)
            if cc1.button("✅ Place Order", type="primary", use_container_width=True, key="btn_checkout"):
                st.session_state.pending_question = "Place my order and checkout"
                st.rerun()
            if cc2.button("Clear Cart", use_container_width=True, key="btn_clear_cart"):
                st.session_state.pending_question = "Clear my cart"
                st.rerun()

    # Live Customer Orders Panel
    with st.container(border=True):
        st.markdown(f"#### 📦 Orders for `{st.session_state.customer_id}`")
        if not customer_orders:
            st.caption("No orders placed yet for this customer.")
        else:
            for o in reversed(customer_orders[-5:]):
                st.markdown(
                    f"**`{o['order_id']}`** · ₹{float(o['order_total']):,.2f} · `{o['order_status']}`  \n"
                    f"<small>{o['items_summary']} ({o['delivery_status']})</small>",
                    unsafe_allow_html=True,
                )
                oc1, oc2 = st.columns(2)
                if oc1.button("Track", key=f"trk_{o['order_id']}", use_container_width=True):
                    st.session_state.order_id = o["order_id"]
                    st.session_state.pending_question = f"Check status of order {o['order_id']} for {st.session_state.customer_id}"
                    st.rerun()
                if oc2.button("Need Help", key=f"hlp_{o['order_id']}", use_container_width=True):
                    st.session_state.order_id = o["order_id"]
                    st.session_state.pending_question = f"I need human support for order {o['order_id']}"
                    st.rerun()
                st.divider()

typed_prompt = st.chat_input("Ask about products, cart, orders, policies, or human support...")
if typed_prompt:
    st.session_state["_active_prompt"] = typed_prompt
    st.rerun()

st.markdown('<div class="footer-note">Support Studio Pro · Architecture-Aligned Multi-Agent E-Commerce Suite</div>', unsafe_allow_html=True)

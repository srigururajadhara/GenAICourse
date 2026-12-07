import pandas as pd
import streamlit as st

from src.utils.analytics_utils import (
    HAS_PLOTLY,
    build_category_revenue_chart,
    build_faq_coverage_chart,
    build_orders_by_status_chart,
    build_tickets_by_status_chart,
    get_category_revenue_df,
    get_faq_coverage_df,
    get_orders_by_status_df,
    get_tickets_by_status_df,
)
from src.utils.escalation_utils import (
    TRANSITIONS,
    advance_ticket_status,
    build_closing_email_preview,
    load_tickets,
    send_closing_email,
)
from src.utils.excel_utils import (
    read_cart_query_log,
    read_order_query_log,
    read_orders,
    read_products,
)
from src.utils.faq_utils import read_faqs

st.set_page_config(
    page_title="Support Command Center | Support Studio Pro",
    page_icon="📊",
    layout="wide",
)

st.markdown(
    """
    <style>
    .stApp { background: #f4f7fa; color: #0f172a; }
    .main .block-container { max-width: 1500px; padding: 1.5rem 2rem 3rem; color: #0f172a; }
    .main .block-container h1, .main .block-container h2, .main .block-container h3,
    .main .block-container p, .main .block-container label, .main .block-container span,
    .main .block-container li, .main .block-container small { color: #0f172a; }
    .cmd-hero {
        background: linear-gradient(125deg, #0f1e33 0%, #17344d 60%, #0d6e68 100%);
        border-radius: 22px;
        padding: 24px 30px;
        margin-bottom: 18px;
        box-shadow: 0 14px 34px rgba(15, 30, 51, 0.14);
    }
    .cmd-eyebrow { color: #5eead4 !important; font-size: 11px; font-weight: 800; letter-spacing: 2px; text-transform: uppercase; }
    .cmd-title { color: #f8fafc !important; font-size: 30px; font-weight: 800; margin: 6px 0 4px; }
    .cmd-sub { color: #cbd5e1 !important; font-size: 14px; }
    div[data-testid="stMetric"] {
        background: #ffffff;
        border: 1px solid #e2e8f0;
        border-radius: 16px;
        padding: 14px 18px;
        box-shadow: 0 4px 14px rgba(15, 23, 42, 0.04);
    }
    button[kind="primary"] { background: #0d9488 !important; border-color: #0d9488 !important; color: #ffffff !important; border-radius: 10px; }
    </style>
    """,
    unsafe_allow_html=True,
)

st.markdown(
    """
    <div class="cmd-hero">
      <div class="cmd-eyebrow">Operations & Executive Analytics</div>
      <div class="cmd-title">Support Command Center</div>
      <div class="cmd-sub">Monitor live store KPIs, manage human escalations across OPEN → IN_PROGRESS → RESOLVED → CLOSED, and audit agent logs.</div>
    </div>
    """,
    unsafe_allow_html=True,
)

if st.button("↻ Refresh Live Workbook Data"):
    st.rerun()

orders_df = pd.DataFrame(read_orders())
products_df = pd.DataFrame(read_products())
from src.utils.excel_utils import DEMO_CUSTOMER_DIRECTORY

tickets_df = load_tickets()
if not tickets_df.empty:
    if "customer_id" in tickets_df.columns and "customer_name" in tickets_df.columns:
        def _resolve_customer_name(row):
            existing = str(row.get("customer_name") or "").strip()
            if existing:
                return existing
            cid = str(row.get("customer_id") or "").strip().upper()
            if cid in DEMO_CUSTOMER_DIRECTORY:
                return DEMO_CUSTOMER_DIRECTORY[cid][0]
            return ""
        tickets_df["customer_name"] = tickets_df.apply(_resolve_customer_name, axis=1)
    if "timestamp" in tickets_df.columns:
        tickets_df = tickets_df.sort_values("timestamp", ascending=False).reset_index(drop=True)
faqs_df = pd.DataFrame(read_faqs())
order_log_df = pd.DataFrame(read_order_query_log())
cart_log_df = pd.DataFrame(read_cart_query_log())

total_revenue = float(orders_df["order_total"].sum()) if not orders_df.empty and "order_total" in orders_df.columns else 0.0
open_tickets = int(tickets_df["resolution_status"].isin(["OPEN", "IN_PROGRESS"]).sum()) if not tickets_df.empty else 0
resolved_closed = int(tickets_df["resolution_status"].isin(["RESOLVED", "CLOSED"]).sum()) if not tickets_df.empty else 0
low_stock = int((products_df["stock_quantity"].astype(int) <= 5).sum()) if not products_df.empty else 0

m1, m2, m3, m4, m5 = st.columns(5)
m1.metric("Store Revenue", f"₹{total_revenue:,.0f}")
m2.metric("Total Orders", len(orders_df))
m3.metric("Active Escalations", open_tickets)
m4.metric("Resolved / Closed", resolved_closed)
m5.metric("Low-Stock SKUs (≤5)", low_stock)

tab_tickets, tab_bi, tab_audit = st.tabs(["🎫 Escalation Workbench", "📈 Executive Analytics", "📚 Excel Audit Logs"])

# ---------------- TAB 1: EXECUTIVE ANALYTICS ----------------
with tab_bi:
    if not HAS_PLOTLY:
        st.caption("Showing native Streamlit charts. Install `plotly` (`pip install plotly`) for interactive donut & dual-axis charts.")
    c1, c2 = st.columns(2, gap="medium")
    with c1:
        if HAS_PLOTLY:
            st.plotly_chart(build_orders_by_status_chart(orders_df), use_container_width=True)
        else:
            st.markdown("#### Orders by Status")
            st.bar_chart(get_orders_by_status_df(orders_df).set_index("Status")["Orders"])
    with c2:
        if HAS_PLOTLY:
            st.plotly_chart(build_category_revenue_chart(orders_df, products_df), use_container_width=True)
        else:
            st.markdown("#### Revenue by Product Category (₹)")
            st.bar_chart(get_category_revenue_df(orders_df, products_df).set_index("Category")["Revenue"])

    c3, c4 = st.columns(2, gap="medium")
    with c3:
        if HAS_PLOTLY:
            st.plotly_chart(build_tickets_by_status_chart(tickets_df), use_container_width=True)
        else:
            st.markdown("#### Escalation Lifecycle Distribution")
            st.bar_chart(get_tickets_by_status_df(tickets_df).set_index("Status")["Tickets"])
    with c4:
        if HAS_PLOTLY:
            st.plotly_chart(build_faq_coverage_chart(faqs_df), use_container_width=True)
        else:
            st.markdown("#### FAQ Knowledge Coverage by Category")
            st.bar_chart(get_faq_coverage_df(faqs_df).set_index("Category")["Articles"])

# ---------------- TAB 2: ESCALATION WORKBENCH ----------------
with tab_tickets:
    if tickets_df.empty:
        st.info("No escalation tickets recorded yet.")
    else:
        fc1, fc2, fc3 = st.columns([1, 1, 1.5])
        status_filter = fc1.selectbox("Filter by status", ["ALL", "OPEN", "IN_PROGRESS", "RESOLVED", "CLOSED", "CANCELLED"])
        types = sorted(tickets_df["ticket_type"].replace("", "General Support").unique().tolist())
        type_filter = fc2.selectbox("Filter by type", ["ALL", *types])
        search_txt = fc3.text_input("Search tickets", placeholder="Ticket ID, customer, order ID, or query...")

        filtered = tickets_df.copy()
        if status_filter != "ALL":
            filtered = filtered[filtered["resolution_status"] == status_filter]
        if type_filter != "ALL":
            filtered = filtered[filtered["ticket_type"].replace("", "General Support") == type_filter]
        if search_txt.strip():
            needle = search_txt.strip().lower()
            mask = filtered.astype(str).apply(lambda col: col.str.lower().str.contains(needle, regex=False)).any(axis=1)
            filtered = filtered[mask]

        display_cols = ["escalation_id", "timestamp", "customer_name", "customer_id", "order_id", "ticket_type", "approval_status", "email_status", "resolution_status"]
        st.dataframe(filtered[display_cols], use_container_width=True, hide_index=True)

        if not filtered.empty:
            st.divider()
            ticket_ids = filtered["escalation_id"].astype(str).tolist()
            if st.session_state.get("selected_dashboard_ticket") not in ticket_ids:
                st.session_state["selected_dashboard_ticket"] = ticket_ids[0]
            selected_id = st.selectbox(
                "Select ticket to manage",
                ticket_ids,
                key="selected_dashboard_ticket",
                format_func=lambda tid: f"{tid} · {str(filtered.loc[filtered['escalation_id'].astype(str) == tid, 'customer_name'].iloc[0] or 'Customer')} ({str(filtered.loc[filtered['escalation_id'].astype(str) == tid, 'resolution_status'].iloc[0])})",
            )
            rec = filtered[filtered["escalation_id"].astype(str) == selected_id].iloc[0].to_dict()
            cur_status = str(rec.get("resolution_status") or "OPEN").upper()
            next_status = TRANSITIONS.get(cur_status)

            left, right = st.columns([1.2, 1], gap="large")
            with left:
                st.markdown(f"#### Ticket `{selected_id}` — `{cur_status}`")
                st.markdown(
                    f"**Customer:** {rec.get('customer_name') or 'Not provided'} (`{rec.get('customer_id') or '—'}`)  \n"
                    f"**Email:** `{rec.get('customer_email') or 'No email recorded'}` · **Order:** `{rec.get('order_id') or '—'}`  \n"
                    f"**Type:** {rec.get('ticket_type') or 'General Support'} · **Approval:** `{rec.get('approval_status')}` · **Email:** `{rec.get('email_status')}`"
                )
                st.markdown(f"**Customer Query:** {rec.get('customer_query') or '—'}")
                st.markdown(f"**Escalation Reason:** {rec.get('escalation_reason') or '—'}")
                with st.expander("Conversation summary"):
                    st.write(rec.get("conversation_summary") or "No summary recorded.")
                with st.expander("Resolution notes history", expanded=True):
                    st.text(rec.get("resolution_notes") or "No notes yet.")

            with right:
                st.markdown("#### Lifecycle Progress")
                steps = ["OPEN", "IN_PROGRESS", "RESOLVED", "CLOSED"]
                cur_idx = steps.index(cur_status) if cur_status in steps else 0
                for i, step in enumerate(steps):
                    icon = "✅" if i < cur_idx else ("🔵" if i == cur_idx else "⚪")
                    st.write(f"{icon} **{step.replace('_', ' ').title()}**")
                st.caption(f"Last updated: {rec.get('status_updated_at') or '—'} · Handler: {rec.get('resolved_by') or 'Unassigned'}")

                if next_status:
                    with st.form("advance_ticket_form", clear_on_submit=True):
                        agent_name = st.text_input("Support team member", placeholder="e.g., Priya Nair")
                        work_note = st.text_area("Resolution / work note", placeholder="Document verification steps and outcome...", height=100)
                        submitted = st.form_submit_button(f"Advance to {next_status}", type="primary", use_container_width=True)
                    if submitted:
                        try:
                            advance_ticket_status(selected_id, next_status, agent_name, work_note)
                            st.success(f"Ticket {selected_id} moved to {next_status}.")
                            st.rerun()
                        except Exception as exc:
                            st.error(str(exc))
                else:
                    st.success("Ticket lifecycle is complete.")

            if cur_status == "RESOLVED":
                st.divider()
                st.markdown("#### ✉️ Customer Closing Email")
                closing_note = st.text_area(
                    "Closing summary for customer",
                    value="We have completed the requested action on your ticket. Please reply if you need any further help.",
                    key="closing_note_box",
                )
                preview = build_closing_email_preview(rec, closing_note)
                with st.expander("Preview closing email"):
                    st.markdown(f"**To:** `{preview['to'] or 'No email on file'}`  \n**Subject:** `{preview['subject']}`")
                    st.code(preview["body"], language="text")
                if st.button("Send Closing Email to Customer", type="primary", disabled=not preview["to"] or not closing_note.strip()):
                    try:
                        send_closing_email(rec, closing_note)
                        st.success("Closing email sent and logged in Escalation_Log.xlsx.")
                        st.rerun()
                    except Exception as exc:
                        st.error(f"Email not sent: {exc}")

# ---------------- TAB 3: EXCEL AUDIT LOGS ----------------
with tab_audit:
    a1, a2, a3, a4 = st.tabs(["Cart Query Log", "Order Query Log", "Product Inventory", "FAQ Knowledge Base"])
    with a1:
        st.dataframe(cart_log_df, use_container_width=True, hide_index=True)
    with a2:
        st.dataframe(order_log_df, use_container_width=True, hide_index=True)
    with a3:
        st.dataframe(products_df, use_container_width=True, hide_index=True)
    with a4:
        st.dataframe(faqs_df, use_container_width=True, hide_index=True)

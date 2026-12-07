from pathlib import Path
from datetime import datetime
from email.message import EmailMessage
import os
import smtplib

import pandas as pd
import streamlit as st
from dotenv import load_dotenv
from openpyxl import load_workbook

PROJECT_ROOT = Path(__file__).resolve().parents[1]
WORKBOOK_PATH = PROJECT_ROOT / "data" / "Escalation_Log.xlsx"
SHEET_NAME = "Escalation_Log"
load_dotenv(PROJECT_ROOT / ".env")

EXPECTED_COLUMNS = [
    "escalation_id", "timestamp", "customer_id", "order_id", "customer_name",
    "customer_email", "ticket_type", "customer_contact_status", "customer_query",
    "escalation_reason", "conversation_summary", "approval_status", "email_status",
    "resolution_status", "resolved_by", "resolution_notes", "status_updated_at",
]
TRANSITIONS = {"OPEN": "IN_PROGRESS", "IN_PROGRESS": "RESOLVED", "RESOLVED": "CLOSED", "CLOSED": None}

st.set_page_config(page_title="Support Command Center", page_icon="🎫", layout="wide")
st.markdown("""
<style>
.stApp{background:#f4f7fb;color:#182536}
.main .block-container{max-width:1500px;padding:1.7rem 2.2rem 3rem;color:#182536}
.main .block-container h1,.main .block-container h2,.main .block-container h3,
.main .block-container p,.main .block-container label,.main .block-container span,
.main .block-container li,.main .block-container small{color:#182536}
.main .block-container [data-testid="stMetric"] label,
.main .block-container [data-testid="stMetric"] [data-testid="stMetricValue"],
.main .block-container [data-testid="stMetric"] [data-testid="stMetricDelta"]{color:#182536!important}
.main .block-container [data-testid="stDataFrame"] *{color:#182536}
.main .block-container [data-testid="stSelectbox"] div,
.main .block-container [data-testid="stTextInput"] input,
.main .block-container [data-testid="stTextArea"] textarea{background:#fff;color:#182536!important}
.main .block-container button[kind="primary"]{background:#0f9f8d;border-color:#0f9f8d;color:#fff!important}
.main .block-container button[kind="secondary"]{background:#fff;border:1px solid #dce4ed;color:#182536!important;border-radius:12px}

.ticket-hero{background:linear-gradient(120deg,#132238,#203a52 65%,#17605d);color:#f5f8fc;border-radius:24px;padding:27px 32px;margin-bottom:22px;box-shadow:0 15px 40px #14243a18}
.ticket-eyebrow{font-size:11px;letter-spacing:2px;color:#85e3d0;font-weight:800;text-transform:uppercase}
.ticket-heading{font-size:32px;font-weight:760;letter-spacing:-.7px;margin:7px 0}.ticket-sub{color:#c5d4e2;font-size:14px}
div[data-testid="stMetric"]{background:#fff;border:1px solid #e4eaf2;border-radius:16px;padding:16px 18px;box-shadow:0 4px 18px #1b314508}
div[data-testid="stVerticalBlock"] div[data-testid="stPlotlyChart"],div[data-testid="stVerticalBlock"] div[data-testid="stArrowVegaLiteChart"]{background:#fff;border:1px solid #e4eaf2;border-radius:16px;padding:10px}
.ticket-panel{background:#fff;border:1px solid #e4eaf2;border-radius:18px;padding:20px}.muted{color:#758397;font-size:12px}
.status-pill{display:inline-block;padding:5px 11px;border-radius:20px;background:#e8f6f2;color:#127b68;font-size:12px;font-weight:700}
button[kind="primary"]{background:#13a88e;border-color:#13a88e}
</style>
""", unsafe_allow_html=True)


def load_tickets():
    if not WORKBOOK_PATH.exists():
        raise FileNotFoundError(f"Escalation workbook not found: {WORKBOOK_PATH}")
    wb = load_workbook(WORKBOOK_PATH, read_only=True, data_only=True)
    try:
        if SHEET_NAME not in wb.sheetnames:
            raise ValueError(f"Worksheet '{SHEET_NAME}' is missing.")
        ws = wb[SHEET_NAME]
        rows = list(ws.iter_rows(values_only=True))
        if not rows:
            return pd.DataFrame(columns=EXPECTED_COLUMNS)
        headers = [str(v).strip().lower() if v is not None else "" for v in rows[0]]
        records = []
        for row in rows[1:]:
            if not any(v is not None for v in row):
                continue
            records.append({h: row[i] if i < len(row) else None for i, h in enumerate(headers) if h})
        df = pd.DataFrame(records)
        for c in EXPECTED_COLUMNS:
            if c not in df.columns:
                df[c] = ""
        for c in ["resolution_status", "approval_status", "email_status"]:
            df[c] = df[c].fillna("").astype(str).str.strip().str.upper()
        df["resolution_status"] = df["resolution_status"].replace("", "OPEN")
        df["_created"] = pd.to_datetime(df["timestamp"], errors="coerce")
        return df.sort_values("_created", ascending=False, na_position="last")
    finally:
        wb.close()


def update_ticket(ticket_id, status=None, member="", note=""):
    wb = load_workbook(WORKBOOK_PATH)
    try:
        ws = wb[SHEET_NAME]
        headers = [str(c.value).strip().lower() if c.value is not None else "" for c in ws[1]]
        for c in ["resolved_by", "resolution_notes", "status_updated_at"]:
            if c not in headers:
                headers.append(c)
                ws.cell(1, len(headers), c)
        indexes = {name: headers.index(name) + 1 for name in headers if name}
        target = None
        for row in range(2, ws.max_row + 1):
            if str(ws.cell(row, indexes["escalation_id"]).value or "").strip() == str(ticket_id):
                target = row
                break
        if target is None:
            raise ValueError(f"Ticket {ticket_id} was not found.")
        current = str(ws.cell(target, indexes["resolution_status"]).value or "OPEN").strip().upper()
        if status:
            if TRANSITIONS.get(current) != status:
                raise ValueError(f"Invalid status transition: {current} → {status}")
            if status in {"RESOLVED", "CLOSED"} and not note.strip():
                raise ValueError("A resolution/closing note is required.")
            ws.cell(target, indexes["resolution_status"], status)
        if member.strip():
            ws.cell(target, indexes["resolved_by"], member.strip())
        if note.strip():
            old = ws.cell(target, indexes["resolution_notes"]).value or ""
            stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            entry = f"[{stamp}] {member.strip() or 'Support'}: {note.strip()}"
            ws.cell(target, indexes["resolution_notes"], f"{old}\n{entry}".strip())
        ws.cell(target, indexes["status_updated_at"], datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
        wb.save(WORKBOOK_PATH)
    finally:
        wb.close()


def send_closing_email(record, closing_note):
    settings = {key: os.getenv(key) for key in ["SMTP_HOST", "SMTP_PORT", "SMTP_USERNAME", "SMTP_PASSWORD"]}
    missing = [key for key, value in settings.items() if not value]
    recipient = str(record.get("customer_email") or "").strip()
    if missing:
        raise RuntimeError("Email settings missing: " + ", ".join(missing))
    if "@" not in recipient:
        raise RuntimeError("A valid customer email is required before sending the closing email.")
    email = EmailMessage()
    email["Subject"] = f"Support ticket {record.get('escalation_id')} – resolution update"
    email["From"] = settings["SMTP_USERNAME"]
    email["To"] = recipient
    email.set_content(
        f"Hello {record.get('customer_name') or 'Customer'},\n\n"
        f"Your support ticket {record.get('escalation_id')} has been resolved.\n\n"
        f"Resolution: {closing_note}\n\n"
        "Thank you for contacting our support team.\n"
    )
    with smtplib.SMTP(settings["SMTP_HOST"], int(settings["SMTP_PORT"]), timeout=20) as server:
        server.starttls()
        server.login(settings["SMTP_USERNAME"], settings["SMTP_PASSWORD"])
        server.send_message(email)


st.markdown("""
<div class="ticket-hero">
  <div class="ticket-eyebrow">Operations · Human support</div>
  <div class="ticket-heading">Support Command Center</div>
  <div class="ticket-sub">Review escalations, track service health, resolve customer issues, and close the loop with customers.</div>
</div>
""", unsafe_allow_html=True)

if st.button("↻ Refresh ticket data"):
    st.rerun()

try:
    df = load_tickets()
except Exception as exc:
    st.error(f"Could not load support tickets: {exc}")
    st.stop()

if df.empty:
    st.info("No escalation tickets are available yet. Customer escalations will appear here.")
    st.stop()

status = df["resolution_status"]
open_n = int((status == "OPEN").sum())
inprog_n = int((status == "IN_PROGRESS").sum())
resolved_n = int((status == "RESOLVED").sum())
closed_n = int((status == "CLOSED").sum())
needs_email = int(df["email_status"].str.contains("FAILED|NOT_SENT", regex=True).sum())

m1, m2, m3, m4, m5 = st.columns(5)
m1.metric("All tickets", len(df))
m2.metric("Needs attention", open_n + inprog_n)
m3.metric("Resolved", resolved_n)
m4.metric("Closed", closed_n)
m5.metric("Email follow-up", needs_email)

left, right = st.columns([1.25, 1], gap="large")
with left:
    st.markdown("### Ticket activity")
    status_chart = df["resolution_status"].value_counts().reindex(["OPEN", "IN_PROGRESS", "RESOLVED", "CLOSED"], fill_value=0)
    st.bar_chart(status_chart, height=220)
with right:
    st.markdown("### Ticket categories")
    category_chart = df["ticket_type"].fillna("General Support").replace("", "General Support").value_counts().head(6)
    if category_chart.empty:
        st.caption("Category analytics will appear as tickets are created.")
    else:
        st.bar_chart(category_chart, height=220)

st.divider()
st.markdown("### Ticket queue")
f1, f2, f3 = st.columns([1, 1, 1.5])
with f1:
    status_options = ["ALL", *sorted(df["resolution_status"].unique().tolist())]
    selected_status = st.selectbox("Status", status_options)
with f2:
    type_options = ["ALL", *sorted(df["ticket_type"].fillna("General Support").replace("", "General Support").unique().tolist())]
    selected_type = st.selectbox("Ticket type", type_options)
with f3:
    query = st.text_input("Search", placeholder="Ticket ID, customer, order, or issue")
filtered = df.copy()
if selected_status != "ALL": filtered = filtered[filtered["resolution_status"] == selected_status]
if selected_type != "ALL": filtered = filtered[filtered["ticket_type"].fillna("General Support").replace("", "General Support") == selected_type]
if query.strip():
    search_cols = ["escalation_id", "customer_name", "customer_email", "customer_id", "order_id", "customer_query"]
    mask = pd.Series(False, index=filtered.index)
    for col in search_cols:
        mask |= filtered[col].fillna("").astype(str).str.contains(query.strip(), case=False, regex=False)
    filtered = filtered[mask]

show_cols = ["escalation_id", "customer_name", "ticket_type", "resolution_status", "email_status", "timestamp"]
queue = filtered[show_cols].rename(columns={"escalation_id":"Ticket", "customer_name":"Customer", "ticket_type":"Type", "resolution_status":"Status", "email_status":"Email", "timestamp":"Created"})
st.dataframe(queue, use_container_width=True, hide_index=True)

if filtered.empty:
    st.info("No tickets match your filters.")
    st.stop()

st.divider()
st.markdown("### Ticket workspace")
ticket_ids = filtered["escalation_id"].fillna("").astype(str).tolist()
selected_id = st.selectbox("Open ticket", ticket_ids, format_func=lambda x: f"{x} · {str(df.loc[df['escalation_id'].astype(str)==x, 'customer_name'].iloc[0] or 'Customer')}")
record = df[df["escalation_id"].astype(str) == selected_id].iloc[0].to_dict()
current = str(record.get("resolution_status") or "OPEN").upper()
next_status = TRANSITIONS.get(current)

info, activity = st.columns([1.05, 1], gap="large")
with info:
    st.markdown("#### Customer & issue")
    st.markdown(f"**{record.get('customer_name') or 'Customer'}**  ·  `{record.get('customer_email') or 'No email on file'}`")
    st.caption(f"Customer ID: {record.get('customer_id') or '—'}  |  Order ID: {record.get('order_id') or '—'}")
    st.markdown(f"**Ticket type:** {record.get('ticket_type') or 'General Support'}")
    st.markdown(f"**Customer query**\n\n{record.get('customer_query') or 'No query recorded.'}")
    st.markdown(f"**Escalation reason**\n\n{record.get('escalation_reason') or 'Not specified.'}")
    with st.expander("Conversation summary"):
        st.write(record.get("conversation_summary") or "No summary available.")
    with st.expander("Resolution history"):
        st.text(record.get("resolution_notes") or "No notes recorded yet.")
with activity:
    st.markdown("#### Resolution progress")
    steps = ["OPEN", "IN_PROGRESS", "RESOLVED", "CLOSED"]
    current_index = steps.index(current) if current in steps else 0
    for idx, step in enumerate(steps):
        icon = "✓" if idx < current_index else ("●" if idx == current_index else "○")
        st.write(f"{icon} **{step.replace('_', ' ').title()}**")
    st.caption(f"Last updated: {record.get('status_updated_at') or 'Not updated'}")
    st.caption(f"Last handled by: {record.get('resolved_by') or 'Not assigned'}")

if next_status:
    st.markdown(f"#### Next action: {next_status.replace('_', ' ').title()}")
    with st.form("ticket_action_form", clear_on_submit=True):
        agent_name = st.text_input("Support team member", placeholder="Name of the person handling this ticket")
        resolution_note = st.text_area("Work note / resolution note", placeholder="What was checked, what action was taken, and the customer outcome…", height=120)
        submit = st.form_submit_button(f"Move ticket to {next_status}", type="primary", use_container_width=True)
    if submit:
        if not agent_name.strip():
            st.error("Enter the support team member name.")
        elif next_status in {"RESOLVED", "CLOSED"} and not resolution_note.strip():
            st.error("A resolution or closing note is required for this status.")
        else:
            try:
                update_ticket(selected_id, next_status, agent_name, resolution_note)
                st.success(f"{selected_id} updated to {next_status}.")
                st.rerun()
            except Exception as exc:
                st.error(str(exc))
else:
    st.success("This ticket is closed. The workflow is complete.")

if current == "RESOLVED":
    st.markdown("#### Customer closing email")
    closing_note = st.text_area("Email resolution summary", value="We have completed the requested support action. Please reply to this email if you need further assistance.", height=100, key="closing_email_summary")
    recipient = str(record.get("customer_email") or "").strip()
    st.caption(f"To: {recipient or 'No customer email recorded'}")
    with st.expander("Preview email"):
        st.markdown(f"**Subject:** Support ticket {selected_id} – resolution update")
        st.write(f"Hello {record.get('customer_name') or 'Customer'},")
        st.write(f"Your support ticket {selected_id} has been resolved.")
        st.write(closing_note)
        st.write("Thank you for contacting our support team.")
    if st.button("Send closing email to customer", type="primary", disabled=not recipient or not closing_note.strip()):
        try:
            send_closing_email(record, closing_note)
            old_email_status = str(record.get("email_status") or "")
            new_email_status = (old_email_status + " | CLOSING_SENT").strip(" |")
            wb = load_workbook(WORKBOOK_PATH)
            ws = wb[SHEET_NAME]
            headers = [str(c.value).strip().lower() if c.value is not None else "" for c in ws[1]]
            id_col, email_col = headers.index("escalation_id") + 1, headers.index("email_status") + 1
            for row in range(2, ws.max_row + 1):
                if str(ws.cell(row, id_col).value or "").strip() == selected_id:
                    ws.cell(row, email_col, new_email_status)
                    break
            wb.save(WORKBOOK_PATH); wb.close()
            st.success("Closing email sent. You can now close the ticket using the next status action.")
            st.rerun()
        except Exception as exc:
            st.error(f"Closing email was not sent: {exc}")

st.caption("Ticket changes are written to data/Escalation_Log.xlsx. Email is sent only after an explicit button click.")

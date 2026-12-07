import re
from datetime import datetime
from email.message import EmailMessage
from pathlib import Path
import smtplib
from uuid import uuid4

import pandas as pd
from openpyxl import load_workbook

from src.config import get_smtp_config

PROJECT_ROOT = Path(__file__).resolve().parents[2]
WORKBOOK_PATH = PROJECT_ROOT / "data" / "Escalation_Log.xlsx"
SHEET_NAME = "Escalation_Log"

REQUIRED_COLUMNS = [
    "escalation_id", "timestamp", "customer_id", "order_id",
    "customer_query", "escalation_reason", "conversation_summary",
    "approval_status", "email_status", "resolution_status",
]
TRACKING_COLUMNS = ["resolved_by", "resolution_notes", "status_updated_at"]
CUSTOMER_TICKET_COLUMNS = ["customer_name", "customer_email", "ticket_type", "customer_contact_status"]
ALL_COLUMNS = REQUIRED_COLUMNS + TRACKING_COLUMNS + CUSTOMER_TICKET_COLUMNS

TRANSITIONS = {
    "OPEN": "IN_PROGRESS",
    "IN_PROGRESS": "RESOLVED",
    "RESOLVED": "CLOSED",
    "CLOSED": None,
}


def create_escalation_id() -> str:
    return "ESC-" + datetime.now().strftime("%Y%m%d") + "-" + uuid4().hex[:6].upper()


def is_explicit_human_request(question: str) -> bool:
    norm = str(question or "").lower().strip()
    phrases = (
        "human support", "talk to a human", "speak to a human", "real person",
        "live agent", "customer support", "customer service", "customer care",
        "support representative", "service representative", "help desk", "support desk",
        "escalate", "raise a ticket", "create a ticket", "open a ticket",
        "talk to support", "speak to support", "contact support",
        "talk to someone", "speak to someone",
    )
    if any(p in norm for p in phrases):
        return True
    return bool(re.search(
        r"\b(?:talk|speak|connect|transfer|reach|contact|escalate)\b.*\b(?:human|person|someone|agent|representative|support|service|care)\b",
        norm,
    ))


def classify_ticket_type(question: str) -> str:
    text = str(question or "").lower()
    if any(k in text for k in ("refund", "money back", "charge", "payment", "charged")):
        return "Refund & Billing"
    if any(k in text for k in ("return", "replace", "exchange", "damaged", "defective", "broken")):
        return "Returns & Replacement"
    if any(k in text for k in ("delivery", "shipping", "late", "delay", "track", "courier", "lost")):
        return "Delivery & Shipping"
    if any(k in text for k in ("cancel", "order", "ord")):
        return "Order Support"
    if any(k in text for k in ("warranty", "repair", "service")):
        return "Warranty Claim"
    return "General Support"


def log_escalation(
    customer_id="",
    order_id="",
    customer_query="",
    escalation_reason="",
    conversation_summary="",
    approval_status="PENDING",
    email_status="NOT_SENT",
    resolution_status="OPEN",
    customer_name="",
    customer_email="",
    ticket_type="General Support",
    customer_contact_status="NOT_CONTACTED",
) -> str:
    if not WORKBOOK_PATH.exists():
        raise FileNotFoundError(f"Escalation workbook not found: {WORKBOOK_PATH}")
    workbook = load_workbook(WORKBOOK_PATH)
    try:
        if SHEET_NAME not in workbook.sheetnames:
            raise ValueError(f"Worksheet '{SHEET_NAME}' not found in the workbook.")
        worksheet = workbook[SHEET_NAME]
        headers = [str(cell.value).strip().lower() if cell.value is not None else "" for cell in worksheet[1]]
        for column in ALL_COLUMNS:
            if column not in headers:
                worksheet.cell(row=1, column=len(headers) + 1, value=column)
                headers.append(column)
        escalation_id = create_escalation_id()
        record = {
            "escalation_id": escalation_id,
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "customer_id": customer_id or "",
            "order_id": order_id or "",
            "customer_query": customer_query or "",
            "escalation_reason": escalation_reason or "",
            "conversation_summary": conversation_summary or "",
            "approval_status": approval_status or "PENDING",
            "email_status": email_status or "NOT_SENT",
            "resolution_status": resolution_status or "OPEN",
            "resolved_by": "",
            "resolution_notes": "",
            "status_updated_at": "",
            "customer_name": customer_name or "",
            "customer_email": customer_email or "",
            "ticket_type": ticket_type or "General Support",
            "customer_contact_status": customer_contact_status or "NOT_CONTACTED",
        }
        worksheet.append([record.get(h, "") for h in headers])
        workbook.save(WORKBOOK_PATH)
        return escalation_id
    finally:
        workbook.close()


def load_tickets() -> pd.DataFrame:
    if not WORKBOOK_PATH.exists():
        return pd.DataFrame(columns=ALL_COLUMNS)
    wb = load_workbook(WORKBOOK_PATH, read_only=True, data_only=True)
    try:
        if SHEET_NAME not in wb.sheetnames:
            return pd.DataFrame(columns=ALL_COLUMNS)
        ws = wb[SHEET_NAME]
        rows = list(ws.iter_rows(values_only=True))
        if not rows:
            return pd.DataFrame(columns=ALL_COLUMNS)
        headers = [str(v).strip().lower() if v is not None else "" for v in rows[0]]
        records = []
        for row in rows[1:]:
            if not any(v is not None and str(v).strip() != "" for v in row):
                continue
            records.append({h: (row[i] if i < len(row) else "") for i, h in enumerate(headers) if h})
        df = pd.DataFrame(records)
        for col in ALL_COLUMNS:
            if col not in df.columns:
                df[col] = ""
        df = df.fillna("")
        if "resolution_status" in df.columns:
            df["resolution_status"] = df["resolution_status"].astype(str).str.strip().str.upper().replace("", "OPEN")
        return df
    finally:
        wb.close()


def update_escalation_record(escalation_id: str, **updates) -> bool:
    if not WORKBOOK_PATH.exists():
        raise FileNotFoundError(f"Escalation workbook not found: {WORKBOOK_PATH}")
    wb = load_workbook(WORKBOOK_PATH)
    try:
        ws = wb[SHEET_NAME]
        headers = [str(c.value).strip().lower() if c.value is not None else "" for c in ws[1]]
        for key in updates:
            norm = key.strip().lower()
            if norm not in headers:
                ws.cell(row=1, column=len(headers) + 1, value=norm)
                headers.append(norm)
        id_col = headers.index("escalation_id") + 1
        updated = False
        for row_idx in range(2, ws.max_row + 1):
            if str(ws.cell(row_idx, id_col).value or "").strip() == str(escalation_id).strip():
                for key, val in updates.items():
                    ws.cell(row_idx, headers.index(key.strip().lower()) + 1, val)
                updated = True
                break
        if updated:
            wb.save(WORKBOOK_PATH)
        return updated
    finally:
        wb.close()


def advance_ticket_status(escalation_id: str, target_status: str, agent_name: str, note: str) -> dict:
    df = load_tickets()
    match = df[df["escalation_id"].astype(str).str.strip() == str(escalation_id).strip()]
    if match.empty:
        raise ValueError(f"Ticket {escalation_id} not found.")
    row = match.iloc[0]
    current = str(row.get("resolution_status", "OPEN")).strip().upper() or "OPEN"
    expected_next = TRANSITIONS.get(current)
    target = str(target_status).strip().upper()

    if expected_next != target:
        raise ValueError(f"Invalid transition: {current} -> {target}. Expected next status: {expected_next}.")
    if not str(agent_name or "").strip():
        raise ValueError("Support team member name is required.")
    if target in {"RESOLVED", "CLOSED"} and not str(note or "").strip():
        raise ValueError(f"A resolution note is required to move a ticket to {target}.")

    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    prev_notes = str(row.get("resolution_notes", "") or "").strip()
    entry = f"[{ts}] {agent_name.strip()} ({current} -> {target}): {note.strip() or 'Status updated.'}"
    combined_notes = f"{prev_notes}\n{entry}".strip() if prev_notes else entry

    update_escalation_record(
        escalation_id,
        resolution_status=target,
        resolved_by=agent_name.strip(),
        resolution_notes=combined_notes,
        status_updated_at=ts,
    )
    return {
        "escalation_id": escalation_id,
        "previous_status": current,
        "new_status": target,
        "resolved_by": agent_name.strip(),
        "status_updated_at": ts,
    }


def build_escalation_email_preview(escalation: dict) -> dict:
    subject = f"[Support Studio] Escalation {escalation['escalation_id']} — {escalation.get('ticket_type', 'General Support')}"
    body = (
        f"Support Escalation Request\n"
        f"{'=' * 48}\n"
        f"Ticket ID:        {escalation['escalation_id']}\n"
        f"Ticket Type:      {escalation.get('ticket_type', 'General Support')}\n"
        f"Customer Name:    {escalation.get('customer_name') or 'Not provided'}\n"
        f"Customer ID:      {escalation.get('customer_id') or 'Not provided'}\n"
        f"Customer Email:   {escalation.get('customer_email') or 'Not provided'}\n"
        f"Order ID:         {escalation.get('order_id') or 'Not provided'}\n"
        f"Reason:           {escalation.get('escalation_reason') or 'Customer requested support'}\n\n"
        f"Customer Query:\n{escalation.get('customer_query') or ''}\n\n"
        f"Conversation Summary:\n{escalation.get('conversation_summary') or 'N/A'}\n"
    )
    cfg = get_smtp_config()
    return {
        "to": cfg["support_email"] or "support-desk@example.com (configure SUPPORT_EMAIL in .env)",
        "subject": subject,
        "body": body,
    }


def send_escalation_email(escalation: dict) -> dict:
    cfg = get_smtp_config()
    if not all(cfg[k] for k in ("host", "username", "password", "support_email")):
        raise RuntimeError(
            "SMTP settings are incomplete. Set SMTP_HOST, SMTP_PORT, SMTP_USERNAME, "
            "SMTP_PASSWORD (Google App Password), and SUPPORT_EMAIL in .env."
        )
    preview = build_escalation_email_preview(escalation)
    msg = EmailMessage()
    msg["Subject"] = preview["subject"]
    msg["From"] = cfg["username"]
    msg["To"] = cfg["support_email"]
    if escalation.get("customer_email"):
        msg["Reply-To"] = escalation["customer_email"]
    msg.set_content(preview["body"])
    with smtplib.SMTP(cfg["host"], cfg["port"], timeout=20) as server:
        server.starttls()
        server.login(cfg["username"], cfg["password"])
        server.send_message(msg)
    return preview


def build_closing_email_preview(record: dict, closing_note: str) -> dict:
    ticket_id = record.get("escalation_id", "")
    customer_name = record.get("customer_name") or "Valued Customer"
    subject = f"Support Studio Ticket {ticket_id} — Resolution Update"
    body = (
        f"Hello {customer_name},\n\n"
        f"Your support ticket ({ticket_id}) regarding '{record.get('ticket_type') or 'General Support'}' "
        f"has been resolved by our team.\n\n"
        f"Resolution Summary:\n{closing_note.strip()}\n\n"
        f"If you need any further assistance, simply reply to this email and reference {ticket_id}.\n\n"
        f"Warm regards,\nSupport Studio Customer Care"
    )
    return {
        "to": str(record.get("customer_email") or "").strip(),
        "subject": subject,
        "body": body,
    }


def send_closing_email(record: dict, closing_note: str) -> dict:
    cfg = get_smtp_config()
    recipient = str(record.get("customer_email") or "").strip()
    if not recipient:
        raise ValueError("No customer email is recorded on this ticket.")
    if not all(cfg[k] for k in ("host", "username", "password")):
        raise RuntimeError(
            "SMTP settings are incomplete. Configure SMTP_HOST, SMTP_PORT, SMTP_USERNAME, and SMTP_PASSWORD in .env."
        )
    preview = build_closing_email_preview(record, closing_note)
    msg = EmailMessage()
    msg["Subject"] = preview["subject"]
    msg["From"] = cfg["username"]
    msg["To"] = recipient
    msg.set_content(preview["body"])
    with smtplib.SMTP(cfg["host"], cfg["port"], timeout=20) as server:
        server.starttls()
        server.login(cfg["username"], cfg["password"])
        server.send_message(msg)
    old_status = str(record.get("email_status") or "").strip()
    new_status = f"{old_status} | CLOSING_SENT".strip(" |")
    update_escalation_record(
        record["escalation_id"],
        email_status=new_status,
        customer_contact_status="CLOSING_EMAIL_SENT",
    )
    return preview

from datetime import datetime
from pathlib import Path
from uuid import uuid4

from openpyxl import load_workbook


PROJECT_ROOT = Path(__file__).resolve().parents[2]
WORKBOOK_PATH = PROJECT_ROOT / "data" / "Escalation_Log.xlsx"
SHEET_NAME = "Escalation_Log"


# Existing escalation fields are retained. New optional customer/ticket fields
# are appended to the workbook if they are not already present.
REQUIRED_COLUMNS = [
    "escalation_id",
    "timestamp",
    "customer_id",
    "order_id",
    "customer_query",
    "escalation_reason",
    "conversation_summary",
    "approval_status",
    "email_status",
    "resolution_status",
]

TRACKING_COLUMNS = [
    "resolved_by",
    "resolution_notes",
    "status_updated_at",
]

CUSTOMER_TICKET_COLUMNS = [
    "customer_name",
    "customer_email",
    "ticket_type",
]


ALL_COLUMNS = REQUIRED_COLUMNS + TRACKING_COLUMNS + CUSTOMER_TICKET_COLUMNS


def create_escalation_id():
    """Create a unique escalation ID for a new support ticket."""
    return (
        "ESC-"
        + datetime.now().strftime("%Y%m%d")
        + "-"
        + uuid4().hex[:6].upper()
    )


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
):
    """Append an escalation ticket while preserving existing workbook columns.

    Customer ID and Order ID are optional. All existing call sites remain
    compatible because the newly introduced parameters are optional and placed
    at the end of the function signature.
    """
    if not WORKBOOK_PATH.exists():
        raise FileNotFoundError(
            f"Escalation workbook not found: {WORKBOOK_PATH}"
        )

    workbook = load_workbook(WORKBOOK_PATH)

    try:
        if SHEET_NAME not in workbook.sheetnames:
            raise ValueError(
                f"Worksheet '{SHEET_NAME}' not found in the workbook."
            )

        worksheet = workbook[SHEET_NAME]


        # Normalize existing header names, preserving their current order.
        headers = [
            str(cell.value).strip().lower()
            if cell.value is not None
            else ""
            for cell in worksheet[1]
        ]

        # Add any expected columns that are missing. Existing data and columns
        # are not moved or deleted.
        for column in ALL_COLUMNS:
            if column not in headers:
                new_column_index = len(headers) + 1
                worksheet.cell(
                    row=1,
                    column=new_column_index,
                    value=column,
                )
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
        }

        # Write by header name rather than fixed position. This handles
        # workbooks whose tracking columns were appended in an earlier update.
        worksheet.append([record.get(header, "") for header in headers])
        workbook.save(WORKBOOK_PATH)

        return escalation_id

    finally:
        workbook.close()

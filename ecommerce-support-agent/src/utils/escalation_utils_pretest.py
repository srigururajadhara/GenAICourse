
from datetime import datetime
from pathlib import Path
from uuid import uuid4

from openpyxl import load_workbook


# ==================================================
# FILE CONFIGURATION
# ==================================================

PROJECT_ROOT = Path(__file__).resolve().parents[2]

WORKBOOK_PATH = (
    PROJECT_ROOT
    / "data"
    / "Escalation_Log.xlsx"
)

SHEET_NAME = "Escalation_Log"


# ==================================================
# CREATE ESCALATION ID
# ==================================================

def create_escalation_id():
    """
    Generate a unique escalation ID.
    """

    return (
        "ESC-"
        + datetime.now().strftime("%Y%m%d")
        + "-"
        + uuid4().hex[:6].upper()
    )


# ==================================================
# LOG ESCALATION
# ==================================================

def log_escalation(
    customer_id="",
    order_id="",
    customer_query="",
    escalation_reason="",
    conversation_summary="",
    approval_status="PENDING",
    email_status="NOT_SENT",
    resolution_status="OPEN",
):
    """
    Append an escalation record to
    data/Escalation_Log.xlsx.
    """

    if not WORKBOOK_PATH.exists():
        raise FileNotFoundError(
            f"Escalation workbook not found: "
            f"{WORKBOOK_PATH}"
        )

    workbook = load_workbook(
        WORKBOOK_PATH
    )

    try:
        if SHEET_NAME not in workbook.sheetnames:
            raise ValueError(
                f"Worksheet '{SHEET_NAME}' "
                f"not found in {WORKBOOK_PATH.name}. "
                f"Available sheets: {workbook.sheetnames}"
            )

        worksheet = workbook[SHEET_NAME]

        escalation_id = create_escalation_id()

        record = [
            escalation_id,
            datetime.now().strftime(
                "%Y-%m-%d %H:%M:%S"
            ),
            customer_id,
            order_id,
            customer_query,
            escalation_reason,
            conversation_summary,
            approval_status,
            email_status,
            resolution_status,
        ]

        worksheet.append(record)

        workbook.save(WORKBOOK_PATH)

        return escalation_id

    finally:
        workbook.close()


from pathlib import Path
from datetime import datetime
import hashlib

import pandas as pd
import streamlit as st
from openpyxl import load_workbook


# ==================================================
# PAGE CONFIGURATION
# ==================================================

st.set_page_config(
    page_title="Support Dashboard",
    page_icon="🎫",
    layout="wide",
)


# ==================================================
# FILE CONFIGURATION
# ==================================================

PROJECT_ROOT = Path(__file__).resolve().parents[1]

WORKBOOK_PATH = (
    PROJECT_ROOT
    / "data"
    / "Escalation_Log.xlsx"
)

SHEET_NAME = "Escalation_Log"

EXPECTED_COLUMNS = [
    "escalation_id",
    "timestamp",
    "customer_id",
    "order_id",
    "customer_name",
    "customer_email",
    "ticket_type",
    "customer_contact_status",
    "customer_query",
    "escalation_reason",
    "conversation_summary",
    "approval_status",
    "email_status",
    "resolution_status",
    "resolved_by",
    "resolution_notes",
    "status_updated_at",
]

STATUS_TRANSITIONS = {
    "OPEN": "IN_PROGRESS",
    "IN_PROGRESS": "RESOLVED",
    "RESOLVED": "CLOSED",
    "CLOSED": None,
}


# ==================================================
# LOAD ESCALATION DATA
# ==================================================

@st.cache_data(ttl=30)
def load_escalations():
    """
    Load escalation records from the Excel workbook.
    """

    if not WORKBOOK_PATH.exists():
        raise FileNotFoundError(
            f"Escalation workbook not found:\n"
            f"{WORKBOOK_PATH}"
        )

    workbook = load_workbook(
        WORKBOOK_PATH,
        read_only=True,
        data_only=True,
    )

    try:
        if SHEET_NAME not in workbook.sheetnames:
            raise ValueError(
                f"Worksheet '{SHEET_NAME}' "
                f"not found in the workbook."
            )

        worksheet = workbook[SHEET_NAME]

        rows = worksheet.iter_rows(
            values_only=True
        )

        headers = next(rows, None)

        if headers is None:
            return pd.DataFrame(
                columns=EXPECTED_COLUMNS
            )

        headers = [
            str(header).strip().lower()
            if header is not None
            else ""
            for header in headers
        ]

        records = []

        for row in rows:
            if not any(
                value is not None
                for value in row
            ):
                continue

            record = {}

            for index, column in enumerate(headers):
                if column:
                    record[column] = (
                        row[index]
                        if index < len(row)
                        else None
                    )

            records.append(record)

        dataframe = pd.DataFrame(
            records
        )

        for column in EXPECTED_COLUMNS:
            if column not in dataframe.columns:
                dataframe[column] = ""

        dataframe = dataframe[
            EXPECTED_COLUMNS
        ]

        return dataframe

    finally:
        workbook.close()


# ==================================================
# UPDATE ESCALATION STATUS
# ==================================================

def update_escalation_status(
    escalation_id,
    new_status,
    resolved_by,
    resolution_notes,
):
    """
    Update one escalation by its unique ID.

    Existing workbook columns and records are preserved.
    New tracking columns are appended if missing.
    """

    if not WORKBOOK_PATH.exists():
        raise FileNotFoundError(
            f"Escalation workbook not found:\n"
            f"{WORKBOOK_PATH}"
        )

    workbook = load_workbook(
        WORKBOOK_PATH
    )

    try:
        if SHEET_NAME not in workbook.sheetnames:
            raise ValueError(
                f"Worksheet '{SHEET_NAME}' "
                f"not found in the workbook."
            )

        worksheet = workbook[SHEET_NAME]

        # Read and normalize existing headers.
        headers = [
            str(cell.value).strip().lower()
            if cell.value is not None
            else ""
            for cell in worksheet[1]
        ]

        # Append tracking columns only when missing.
        new_columns = [
            "resolved_by",
            "resolution_notes",
            "status_updated_at",
        ]

        for column in new_columns:
            if column not in headers:
                worksheet.cell(
                    row=1,
                    column=len(headers) + 1,
                    value=column,
                )

                headers.append(column)

        # Find required column positions.
        try:
            escalation_id_column = (
                headers.index("escalation_id") + 1
            )

            status_column = (
                headers.index("resolution_status") + 1
            )

            resolved_by_column = (
                headers.index("resolved_by") + 1
            )

            notes_column = (
                headers.index("resolution_notes") + 1
            )

            updated_at_column = (
                headers.index("status_updated_at") + 1
            )

        except ValueError as error:
            raise ValueError(
                "Required workbook columns are missing."
            ) from error

        # Locate the requested escalation.
        target_row = None

        for row_number in range(
            2,
            worksheet.max_row + 1,
        ):
            value = worksheet.cell(
                row=row_number,
                column=escalation_id_column,
            ).value

            if str(value).strip() == str(
                escalation_id
            ).strip():
                target_row = row_number
                break

        if target_row is None:
            raise ValueError(
                f"Escalation ID not found: "
                f"{escalation_id}"
            )

        current_status = str(
            worksheet.cell(
                row=target_row,
                column=status_column,
            ).value or "OPEN"
        ).strip().upper()

        expected_next_status = (
            STATUS_TRANSITIONS.get(
                current_status
            )
        )

        # Prevent invalid or skipped transitions.
        if new_status != expected_next_status:
            raise ValueError(
                f"Invalid status transition: "
                f"{current_status} → {new_status}"
            )

        resolved_by = resolved_by.strip()
        resolution_notes = resolution_notes.strip()

        if not resolved_by:
            raise ValueError(
                "Support team member name is required."
            )

        if new_status in [
            "RESOLVED",
            "CLOSED",
        ] and not resolution_notes:
            raise ValueError(
                "Resolution notes are required "
                "for RESOLVED or CLOSED status."
            )

        # Update the status.
        worksheet.cell(
            row=target_row,
            column=status_column,
            value=new_status,
        )

        worksheet.cell(
            row=target_row,
            column=resolved_by_column,
            value=resolved_by,
        )

        # Append notes so earlier notes are preserved.
        if resolution_notes:
            existing_notes = worksheet.cell(
                row=target_row,
                column=notes_column,
            ).value

            timestamp = datetime.now().strftime(
                "%Y-%m-%d %H:%M:%S"
            )

            new_note = (
                f"[{timestamp}] "
                f"{resolved_by} "
                f"({new_status}): "
                f"{resolution_notes}"
            )

            if existing_notes:
                combined_notes = (
                    str(existing_notes)
                    + "\n"
                    + new_note
                )
            else:
                combined_notes = new_note

            worksheet.cell(
                row=target_row,
                column=notes_column,
                value=combined_notes,
            )

        worksheet.cell(
            row=target_row,
            column=updated_at_column,
            value=datetime.now().strftime(
                "%Y-%m-%d %H:%M:%S"
            ),
        )

        workbook.save(
            WORKBOOK_PATH
        )

    finally:
        workbook.close()


# ==================================================
# DASHBOARD HEADER
# ==================================================

st.title("🎫 Customer Support Dashboard")

st.caption(
    "View customer support escalation requests "
    "and monitor their current status."
)


# ==================================================
# REFRESH DATA
# ==================================================

if st.button(
    "🔄 Refresh Dashboard",
    use_container_width=False,
):
    load_escalations.clear()
    st.rerun()


# ==================================================
# DISPLAY DATA
# ==================================================

try:
    escalation_df = load_escalations()

except FileNotFoundError as error:
    st.error(str(error))
    st.stop()

except Exception as error:
    st.error(
        "Unable to load escalation records."
    )

    st.exception(error)
    st.stop()


if escalation_df.empty:
    st.info(
        "No escalation requests found "
        "in the workbook."
    )

    st.stop()


# ==================================================
# NORMALIZE STATUS VALUES
# ==================================================

for column in [
    "approval_status",
    "email_status",
    "resolution_status",
]:
    escalation_df[column] = (
        escalation_df[column]
        .fillna("")
        .astype(str)
        .str.strip()
        .str.upper()
    )


# ==================================================
# SORT NEWEST FIRST
# ==================================================

escalation_df["_sort_timestamp"] = (
    pd.to_datetime(
        escalation_df["timestamp"],
        errors="coerce",
    )
)

escalation_df = escalation_df.sort_values(
    by="_sort_timestamp",
    ascending=False,
    na_position="last",
)


# ==================================================
# DASHBOARD METRICS
# ==================================================

total_requests = len(
    escalation_df
)

open_requests = (
    escalation_df["resolution_status"]
    == "OPEN"
).sum()

in_progress_requests = (
    escalation_df["resolution_status"]
    == "IN_PROGRESS"
).sum()

resolved_requests = (
    escalation_df["resolution_status"]
    == "RESOLVED"
).sum()

closed_requests = (
    escalation_df["resolution_status"]
    == "CLOSED"
).sum()


st.subheader("Escalation Overview")

metric1, metric2, metric3, metric4, metric5 = (
    st.columns(5)
)

metric1.metric(
    "Total Requests",
    total_requests,
)

metric2.metric(
    "Open",
    int(open_requests),
)

metric3.metric(
    "In Progress",
    int(in_progress_requests),
)

metric4.metric(
    "Resolved",
    int(resolved_requests),
)

metric5.metric(
    "Closed",
    int(closed_requests),
)


# ==================================================
# FILTERS
# ==================================================

st.divider()

st.subheader("Escalation Requests")

filter_col1, filter_col2, filter_col3 = (
    st.columns(3)
)

with filter_col1:
    resolution_options = sorted(
        escalation_df[
            "resolution_status"
        ].dropna().unique().tolist()
    )

    selected_resolution = st.selectbox(
        "Resolution Status",
        options=[
            "ALL",
            *resolution_options,
        ],
    )

with filter_col2:
    email_options = sorted(
        escalation_df[
            "email_status"
        ].dropna().unique().tolist()
    )

    selected_email = st.selectbox(
        "Email Status",
        options=[
            "ALL",
            *email_options,
        ],
    )

with filter_col3:
    search_text = st.text_input(
        "Search Escalation",
        placeholder=(
            "Enter escalation ID, "
            "customer ID, or order ID"
        ),
    )


filtered_df = escalation_df.copy()

if selected_resolution != "ALL":
    filtered_df = filtered_df[
        filtered_df["resolution_status"]
        == selected_resolution
    ]

if selected_email != "ALL":
    filtered_df = filtered_df[
        filtered_df["email_status"]
        == selected_email
    ]

if search_text.strip():
    search_text = search_text.strip().lower()

    searchable_columns = [
        "escalation_id",
        "customer_id",
        "order_id",
        "customer_name",
        "customer_email",
        "ticket_type",
        "customer_contact_status",
    ]

    search_mask = pd.Series(
        False,
        index=filtered_df.index,
    )

    for column in searchable_columns:
        search_mask |= (
            filtered_df[column]
            .fillna("")
            .astype(str)
            .str.lower()
            .str.contains(
                search_text,
                regex=False,
            )
        )

    filtered_df = filtered_df[
        search_mask
    ]


# ==================================================
# DISPLAY TABLE
# ==================================================

display_df = filtered_df.drop(
    columns=[
        "_sort_timestamp"
    ],
    errors="ignore",
)

display_df = display_df.rename(
    columns={
        "escalation_id": "Escalation ID",
        "timestamp": "Created At",
        "customer_id": "Customer ID",
        "order_id": "Order ID",
        "customer_name": "Customer Name",
        "customer_email": "Customer Email",
        "ticket_type": "Ticket Type",
        "customer_contact_status": "Customer Contact Status",
        "customer_query": "Customer Query",
        "escalation_reason": "Escalation Reason",
        "conversation_summary": "Conversation Summary",
        "approval_status": "Approval Status",
        "email_status": "Email Status",
        "resolution_status": "Resolution Status",
        "resolved_by": "Last Updated By",
        "resolution_notes": "Resolution Notes",
        "status_updated_at": "Status Updated At",
    }
)

st.caption(
    f"Showing {len(display_df)} of "
    f"{total_requests} escalation requests."
)

st.dataframe(
    display_df,
    use_container_width=True,
    hide_index=True,
)


# ==================================================
# VIEW FULL TICKET DETAILS
# ==================================================

st.divider()
st.subheader("View Full Escalation Details")
st.caption(
    "Select a ticket to view customer/contact information, the complete customer query, "
    "conversation summary, and resolution/update notes."
)

view_ticket_options = (
    filtered_df["escalation_id"]
    .fillna("")
    .astype(str)
    .tolist()
)

if view_ticket_options:
    view_ticket_id = st.selectbox(
        "Ticket to view",
        options=view_ticket_options,
        key="view_full_ticket_id",
    )

    # Always fetch the selected ticket from the freshly loaded workbook data.
    # The text-area keys below include a digest of their current content so
    # Streamlit cannot retain text from a previously selected ticket.
    matching_records = escalation_df[
        escalation_df["escalation_id"].astype(str) == view_ticket_id
    ]

    if matching_records.empty:
        st.warning("The selected ticket could not be found in the loaded workbook data.")
        st.stop()

    view_record = matching_records.iloc[0]

    def ticket_display_value(field_name, fallback="Not provided"):
        value = view_record.get(field_name, "")
        if pd.isna(value) or not str(value).strip():
            return fallback
        return str(value).strip()

    st.subheader("Customer / Ticket Information")
    info_col1, info_col2, info_col3, info_col4 = st.columns(4)
    info_col1.write("**Customer Name**")
    info_col1.write(ticket_display_value("customer_name"))
    info_col2.write("**Customer Email**")
    info_col2.write(ticket_display_value("customer_email"))
    info_col3.write("**Ticket Type**")
    info_col3.write(ticket_display_value("ticket_type"))
    info_col4.write("**Contact Status**")
    info_col4.write(ticket_display_value("customer_contact_status"))

    def detail_widget_key(field_name, field_value):
        value_text = "" if field_value is None else str(field_value)
        digest = hashlib.sha1(value_text.encode("utf-8")).hexdigest()[:12]
        return f"view_{field_name}_{view_ticket_id}_{digest}"

    customer_query_full = view_record.get("customer_query") or ""
    conversation_summary_full = view_record.get("conversation_summary") or ""
    resolution_notes_full = view_record.get("resolution_notes") or ""

    detail_col1, detail_col2 = st.columns(2)

    with detail_col1:
        st.text_area(
            "Customer Query (full)",
            value=str(customer_query_full),
            height=180,
            disabled=True,
            key=detail_widget_key("customer_query", customer_query_full),
        )

        st.text_area(
            "Conversation Summary (full)",
            value=str(conversation_summary_full),
            height=220,
            disabled=True,
            key=detail_widget_key("conversation_summary", conversation_summary_full),
        )

    with detail_col2:
        st.text_area(
            "Resolution / Update Notes (full)",
            value=str(resolution_notes_full or "No resolution/update notes recorded yet."),
            height=420,
            disabled=True,
            key=detail_widget_key("resolution_notes", resolution_notes_full),
        )

        st.caption(
            f"Last updated by: {view_record.get('resolved_by') or 'Not recorded'}  |  "
            f"Last status update: {view_record.get('status_updated_at') or 'Not recorded'}"
        )
else:
    st.info("No tickets match the current filters.")


# ==================================================
# TICKET STATUS MANAGEMENT
# ==================================================

st.divider()

st.subheader("Update Escalation Status")

st.write(
    "Select an escalation and move it to "
    "the next status in the support workflow."
)

# Create dropdown options from actual workbook records.
ticket_options = (
    escalation_df[
        "escalation_id"
    ]
    .fillna("")
    .astype(str)
    .tolist()
)

selected_ticket = st.selectbox(
    "Select Escalation ID",
    options=ticket_options,
)

selected_record = escalation_df[
    escalation_df["escalation_id"].astype(str)
    == selected_ticket
].iloc[0]

current_status = str(
    selected_record["resolution_status"]
).strip().upper()

next_status = STATUS_TRANSITIONS.get(
    current_status
)

st.info(
    f"Current Status: **{current_status}**"
)

if next_status is None:
    st.success(
        "This ticket is CLOSED. "
        "No further status update is available."
    )

else:
    st.write(
        f"Next available status: **{next_status}**"
    )

    with st.form(
        "update_escalation_form",
        clear_on_submit=True,
    ):
        support_member = st.text_input(
            "Support Team Member",
            placeholder="Enter your name",
        )

        update_notes = st.text_area(
            "Resolution / Update Notes",
            placeholder=(
                "Enter the work completed or "
                "the resolution details"
            ),
            height=120,
        )

        submitted = st.form_submit_button(
            f"Update Status to {next_status}",
            use_container_width=True,
        )

    if submitted:
        try:
            if not support_member.strip():
                st.error(
                    "Please enter the support "
                    "team member name."
                )

            elif (
                next_status in [
                    "RESOLVED",
                    "CLOSED",
                ]
                and not update_notes.strip()
            ):
                st.error(
                    "Resolution notes are required "
                    "for RESOLVED or CLOSED status."
                )

            else:
                update_escalation_status(
                    escalation_id=selected_ticket,
                    new_status=next_status,
                    resolved_by=support_member,
                    resolution_notes=update_notes,
                )

                load_escalations.clear()

                st.success(
                    f"Escalation {selected_ticket} "
                    f"updated to {next_status}."
                )

                st.rerun()

        except Exception as error:
            st.error(
                "Unable to update escalation status."
            )

            st.exception(error)


# ==================================================
# FOOTER
# ==================================================

st.divider()

st.caption(
    "Escalation records are loaded from "
    "data/Escalation_Log.xlsx. "
    "Status updates are saved to the same workbook."
)

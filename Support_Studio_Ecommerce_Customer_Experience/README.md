# Support Studio — Ecommerce Customer Experience

A learning project that combines an ecommerce customer experience, a CrewAI support workflow, Excel-backed product/order/FAQ data, and a human escalation command center.

## Project features

- Streamlit customer workspace with Support Studio branding, customer/order context, cart summary, and quick actions.
- Managing Agent routes customer questions to the Order Agent or Support Agent.
- Order Agent handles product catalog lookups, order queries, and cart queries/actions.
- Cart actions are logged to `data/Cart_Queries.xlsx` through the Order Agent cart tool.
- Support Agent answers policy/FAQ questions using `data/FAQ_Knowledge.xlsx`.
- Human escalation creates a ticket in `data/Escalation_Log.xlsx` and asks for customer approval before sending the initial support email.
- Support Command Center shows ticket metrics, queue filtering, ticket detail, status workflow, resolution notes, closing-email preview, and explicit closing-email send.
- Ticket lifecycle: `OPEN → IN_PROGRESS → RESOLVED → CLOSED`.

## Current architecture notes

The customer UI is a Streamlit app. In the original ZIP, FastAPI was listed in requirements and shown in a conceptual diagram, but there were no implemented API routes wired into this app. This version therefore does not claim FastAPI is active. A FastAPI service can be added as a separate backend milestone.

## Setup (Python 3.12 recommended)

1. Create and activate a virtual environment:

   ```bash
   python3.12 -m venv .venv
   source .venv/bin/activate
   ```

2. Install dependencies:

   ```bash
   python -m pip install --upgrade pip
   pip install -r requirements.txt
   ```

3. Create your private environment file:

   ```bash
   cp .env.example .env
   ```

   Add your own OpenAI API key. For Gmail SMTP, use a Google App Password. Never commit `.env` or share it in a ZIP.

4. Run the customer app:

   ```bash
   streamlit run app.py
   ```

5. Open the Support Command Center from the Streamlit multipage navigation.

## Data files

- `Product_Details.xlsx` — product catalog and stock information.
- `Order_Queries.xlsx` — order records and order query log.
- `Cart_Queries.xlsx` — cart activity log.
- `FAQ_Knowledge.xlsx` — FAQ knowledge base.
- `Escalation_Log.xlsx` — support ticket records and status history.

## Ticket resolution

Select a ticket in the dashboard, add the support team member and notes, and advance one status at a time. RESOLVED and CLOSED require notes. For a ticket with a customer email, review the closing email preview and send it using the explicit button. Email sending requires valid SMTP settings.

## Security and limitations

- The shared project ZIP intentionally excludes `.env` and private credentials.
- Replace placeholder values in `.env.example` with your own.
- Excel files are used as the demo data store; this is suitable for a learning/MVP project, not concurrent production workloads.
- Cart state is stored in Streamlit session state and is not persistent across browser sessions.
- Agent requests require an active OpenAI API key and network access.


## UI polish update (December 2026)

The initial local preview exposed a theme mismatch: the browser/Streamlit dark theme was being combined with light surfaces, causing low-contrast text and dark chart/button surfaces. The project now includes `.streamlit/config.toml` with a consistent light theme, explicit text contrast, and matching input/button surfaces. The customer landing page now opens with the product catalog visible rather than leaving a large empty state.

Run from the project root so Streamlit loads the theme configuration:

```bash
streamlit run app.py
```

If an old Streamlit server is already running, stop it with `Ctrl+C` and restart after these changes. Streamlit reads theme configuration at startup.


## Customer details in order records

`data/Order_Queries.xlsx` now includes `customer_name` and `customer_email` columns in the `Orders` and `Order_Query_Log` sheets. The included names and `@example.com` email addresses are fictional demo profiles mapped to the existing customer IDs. The Order Agent returns the fields from the matched order and writes them into the query log. Order lookup still requires both order ID and customer ID.


## Order-related customer service flow

When a customer requests human service for an order (for example, "I want customer service for order ORD0009"), the app now preserves the order context and asks for the Customer ID. When the customer replies with a Customer ID, the app verifies the exact order/customer pair against `Orders` before proceeding.

On a successful match, the app fills the ticket's customer name, email, Customer ID and Order ID from the matched order row, logs an `ORDER_SUPPORT_ESCALATION` in `Order_Query_Log`, and creates an `Order & Delivery` support ticket. The ticket remains pending customer approval before the support email is sent. A mismatched Customer ID does not create a ticket and keeps the verification context pending.

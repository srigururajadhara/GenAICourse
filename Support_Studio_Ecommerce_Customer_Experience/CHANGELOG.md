# Changelog — Support Studio

## New project version

- Renamed the deliverable to **Support Studio — Ecommerce Customer Experience** and kept the original uploaded ZIP untouched.
- Reworked the customer app into a wide Support Studio workspace with premium navy/teal styling, customer session metrics, a cart sidebar, quick actions, and product discovery cards.
- Added product search/category filtering and card-level Add to Cart / Ask About actions.
- Removed the old direct cart action path from `app.py`; cart questions and mutations now route through Managing Agent → Order Agent → `Manage Customer Cart` tool.
- Cart tool supports view, add, quantity update, remove/decrement, clear, and writes activity to `Cart_Queries.xlsx`.
- Order lookup tool records each lookup in `Order_Queries.xlsx`.
- Redesigned the Support Dashboard as a Support Command Center with KPIs, ticket queue filters, category/status charts, ticket detail, progress timeline, notes, and status transitions.
- Added customer closing email preview and an explicit send action for resolved tickets.
- Simplified `requirements.txt` to active runtime dependencies and added `.env.example`, `run.sh`, and setup/security documentation.
- Removed the uploaded `.env` and backup files from the deliverable. Credentials are not packaged.

## Existing capabilities retained

- Managing Agent and Support Agent FAQ workflow.
- Product and order Excel data.
- Customer-approved initial support escalation email.
- Ticket workbook and status tracking.


## UI contrast correction
- Added a consistent light Streamlit theme configuration.
- Corrected low-contrast text and dark controls in the customer app and support dashboard.
- Made product discovery visible on first launch.


## Order customer details
- Added `customer_name` and `customer_email` to Orders and Order_Query_Log.
- Populated existing demo orders with fictional profiles using reserved `example.com` addresses.
- Updated workbook generator and Order Agent lookup/query logging.


## Order-related customer service verification
- Preserves an order ID when the customer requests human service for that order.
- Verifies the follow-up Customer ID against the order workbook.
- Populates ticket customer/order details from the matched order row.
- Logs verified order-support escalations and prepares an Order & Delivery ticket.
- Keeps email sending behind the existing explicit customer approval.

# Support Studio Pro — Multi-Agent E-Commerce Customer Experience

An architecture-aligned, multi-agent e-commerce customer experience and operations platform built with **Streamlit**, **CrewAI**, **Plotly**, and **Excel-backed data stores**.

## Architecture Alignment

```
Customer UI (Streamlit: app.py)
 ├──▶ Managing Agent (Intent Router: ORDER | SUPPORT)
 │     ├──▶ ORDER ──▶ Order Agent (CrewAI + Local Fallback)
 │     │               ├── Product_Details.xlsx (Catalog & Stock)
 │     │               ├── Order_Queries.xlsx (Orders + Order_Query_Log)
 │     │               ├── Cart_Queries.xlsx (Cart_Query_Log)
 │     │               └── Cart Utility / Session State (Add, Update, Remove, Clear, Promo, Checkout)
 │     └──▶ SUPPORT ─▶ Support Agent (CrewAI + Local Fallback)
 │                     └── FAQ_Knowledge.xlsx (12 Store Policies & FAQs)
 └──▶ Escalation Utility (Preview + Explicit Customer Approval)
       ├── SMTP Email (Sent only after approval)
       └── Escalation_Log.xlsx ◀──▶ Support Command Center (pages/1_Support_Dashboard.py)
                                     OPEN → IN_PROGRESS → RESOLVED → CLOSED
```

## Key Features

- **Original Nordic Slate + Emerald Teal UI** with crisp light-mode contrast (`.streamlit/config.toml`).
- **Dual-Mode Agent Engine**: Runs live **CrewAI + OpenAI (`gpt-4o-mini`)** when `OPENAI_API_KEY` is configured in `.env`, and seamlessly runs the **Local Deterministic Engine** out-of-the-box so the entire app works immediately without API keys.
- **Live Execution Trace Pills** under every assistant response showing Route (`ORDER` / `SUPPORT` / `ESCALATION`), Agent, Tools/Workbooks used, Engine mode, and latency.
- **Two-Column Customer Workspace**:
  - Left: **AI Concierge** chat + **Product Studio** (search, category filter, stock badge, quantity picker, product inspector).
  - Right: **Live Store State** (real-time cart, promo codes `WELCOME10` & `STUDIO15`, one-click checkout that writes to `Order_Queries.xlsx` and decrements stock in `Product_Details.xlsx`, and live customer order history).
- **Human-in-the-Loop Escalation**: Generates a tracked ticket in `Escalation_Log.xlsx`, displays an email preview, and requires explicit customer approval before sending.
- **Support Command Center (`pages/1_Support_Dashboard.py`)**:
  - Executive KPIs + 4 interactive Plotly BI charts (Orders by Status, Category Revenue & Demand, Escalation Lifecycle, FAQ Coverage).
  - Validated 4-stage ticket workbench (`OPEN → IN_PROGRESS → RESOLVED → CLOSED`) with mandatory resolution notes and customer closing-email preview/send.
  - Live Excel Audit Logs tab for `Cart_Query_Log`, `Order_Query_Log`, `Products`, and `FAQs`.

## Quick Start

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# Optional: copy .env.example to .env and add OPENAI_API_KEY / SMTP credentials
cp .env.example .env

# Run the automated verification suite
python tests/test_suite.py

# Launch the application
streamlit run app.py
```

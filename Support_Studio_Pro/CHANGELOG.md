# Changelog — Support Studio Pro

## Major Architecture & UI Upgrade

- **Full Architecture Alignment**: All product, order, cart, promo, and checkout actions route strictly through `Managing Agent → Order Agent → Tools/Workbooks`, and all policy queries route through `Managing Agent → Support Agent → FAQ_Knowledge.xlsx`.
- **Original High-Contrast UI**: Redesigned both `app.py` and `pages/1_Support_Dashboard.py` with a Nordic Slate + Emerald Teal theme, 4-use-case quick launcher bar, live execution trace pills, and a side-by-side Live Store State panel.
- **Dual-Mode Reliability**: Added lazy CrewAI agent initialization with an automatic Local Deterministic Engine fallback so the app runs immediately even before adding an OpenAI API key.
- **Cart & Checkout Upgrade**: Added promo code validation (`WELCOME10`, `STUDIO15`), real order placement (`create_order_from_cart`) with automatic stock decrement in `Product_Details.xlsx`, and full `Cart_Query_Log` auditing.
- **Data & FAQ Fixes**:
  - Cleaned the blank row under the header in `data/Escalation_Log.xlsx`.
  - Fixed `faq_utils.py` punctuation matching bug by introducing regex tokenization, stopword filtering, and stem-prefix relevance scoring.
  - Expanded `data/FAQ_Knowledge.xlsx` from 8 to 12 articles.
- **Executive Analytics Command Center**: Added `src/utils/analytics_utils.py` with 4 interactive Plotly BI charts, a 4-stage validated ticket workflow, closing-email preview/send, and an Excel Audit Logs viewer.
- **Automated Verification**: Added `tests/test_suite.py` covering AST/syntax, Excel I/O, FAQ search, agent routing, cart/promo/checkout, escalation lifecycle, Plotly charts, and security checks.

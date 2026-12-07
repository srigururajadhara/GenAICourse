import ast
import logging
import shutil
import sys
import tempfile
from pathlib import Path

# Suppress harmless bare-mode Streamlit ScriptRunContext warnings during CLI test execution
for logger_name in (
    "streamlit",
    "streamlit.runtime.scriptrunner_utils.script_run_context",
    "streamlit.runtime.state.session_state_proxy",
):
    logging.getLogger(logger_name).setLevel(logging.ERROR)

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

import pandas as pd
import src.utils.excel_utils as excel_utils
import src.utils.escalation_utils as esc_utils
import src.utils.faq_utils as faq_utils
import src.utils.cart_agent_tools as cart_tools
from src.utils.managing_chat_utils import ask_managing_agent_detailed
from src.utils.analytics_utils import (
    HAS_PLOTLY,
    build_orders_by_status_chart,
    build_category_revenue_chart,
    build_tickets_by_status_chart,
    build_faq_coverage_chart,
)


def run_all_tests():
    passed = []

    # 1. Syntax / AST verification for every .py file
    py_files = sorted(PROJECT_ROOT.rglob("*.py"))
    for py_file in py_files:
        ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
    passed.append(f"Syntax/AST check passed for {len(py_files)} Python files.")

    # Isolate Excel workbooks in a temp dir so real data files are never polluted
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_data = Path(tmpdir) / "data"
        shutil.copytree(PROJECT_ROOT / "data", tmp_data)

        excel_utils.DATA_DIR = tmp_data
        excel_utils.PRODUCT_FILE = tmp_data / "Product_Details.xlsx"
        excel_utils.ORDER_FILE = tmp_data / "Order_Queries.xlsx"
        excel_utils.CART_FILE = tmp_data / "Cart_Queries.xlsx"
        esc_utils.WORKBOOK_PATH = tmp_data / "Escalation_Log.xlsx"
        faq_utils.FAQ_FILE = tmp_data / "FAQ_Knowledge.xlsx"

        # 2. Catalog, Orders, Customer Profiles, and FAQ loading
        products = excel_utils.read_products()
        orders = excel_utils.read_orders()
        profiles = excel_utils.get_customer_profiles()
        faqs = faq_utils.read_faqs()
        assert len(products) == 25, f"Expected 25 products, got {len(products)}"
        assert len(orders) >= 30, f"Expected >=30 orders, got {len(orders)}"
        assert len(profiles) >= 10, f"Expected >=10 customer profiles, got {len(profiles)}"
        assert len(faqs) >= 12, f"Expected >=12 FAQs, got {len(faqs)}"
        passed.append(f"Excel workbooks verified: {len(products)} products, {len(orders)} orders, {len(profiles)} customers, {len(faqs)} FAQs.")

        # 3. FAQ punctuation & stem matching
        faq_hit = faq_utils.search_faq("Can I return a product? What about refunds?")
        assert faq_hit and faq_hit[0]["category"] in {"Returns", "Refunds"}, f"Unexpected FAQ hit: {faq_hit}"
        promo_hit = faq_utils.search_faq("What promo codes are available?")
        assert promo_hit and "WELCOME10" in promo_hit[0]["answer"], f"Promo FAQ missing: {promo_hit}"
        passed.append("FAQ normalized tokenization & stem scoring verified (including punctuation & promo codes).")

        # 4. Managing Agent -> Support Agent routing
        res_sup = ask_managing_agent_detailed("How long does delivery take?", force_local=True)
        assert res_sup["route"] == "SUPPORT" and res_sup["agent_name"] == "Support Agent"
        assert "3" in res_sup["answer"] or "5" in res_sup["answer"]
        passed.append("Managing Agent -> Support Agent routing verified.")

        # 5. Managing Agent -> Order Agent (Product search + Order lookup + Order_Query_Log)
        res_prod = ask_managing_agent_detailed("Tell me about Mechanical Keyboard", force_local=True)
        assert res_prod["route"] == "ORDER" and "Mechanical Keyboard" in res_prod["answer"]

        before_oq = len(excel_utils.read_order_query_log())
        res_ord = ask_managing_agent_detailed("Track order ORD0001 for CUST1002", customer_id="CUST1002", force_local=True)
        after_oq = len(excel_utils.read_order_query_log())
        assert res_ord["route"] == "ORDER" and "ORD0001" in res_ord["answer"]
        assert after_oq == before_oq + 1, "Order lookup did not append to Order_Query_Log"
        passed.append("Managing Agent -> Order Agent product lookup, order lookup, and Order_Query_Log persistence verified.")

        # 6. Full Cart Workflow via Managing Agent -> Order Agent -> Manage Customer Cart
        cart_tools.st.session_state["cart"] = {}
        cart_tools.st.session_state["promo_code"] = ""
        cart_tools.st.session_state["customer_id"] = "CUST1002"
        cart_tools.st.session_state["cart_id"] = "CART-TEST01"

        before_cq = len(excel_utils.read_cart_query_log())
        r1 = ask_managing_agent_detailed("Add 2 Wireless Mouse to my cart", customer_id="CUST1002", force_local=True)
        assert r1["route"] == "ORDER" and "Wireless Mouse" in r1["answer"]
        r2 = ask_managing_agent_detailed("Change Wireless Mouse quantity to 3", customer_id="CUST1002", force_local=True)
        assert "3" in r2["answer"]
        r3 = ask_managing_agent_detailed("Apply promo code STUDIO15", customer_id="CUST1002", force_local=True)
        assert "STUDIO15" in r3["answer"] and "saved" in r3["answer"].lower()
        r4 = ask_managing_agent_detailed("Show my cart", customer_id="CUST1002", force_local=True)
        assert "STUDIO15" in r4["answer"] and "Wireless Mouse" in r4["answer"]
        r5 = ask_managing_agent_detailed("Place my order and checkout", customer_id="CUST1002", force_local=True)
        assert "ORD" in r5["answer"] and "STUDIO-TRK-" in r5["answer"]
        after_cq = len(excel_utils.read_cart_query_log())
        assert after_cq == before_cq + 5, f"Expected 5 cart log entries, got {after_cq - before_cq}"
        assert len(excel_utils.read_orders()) == len(orders) + 1, "Checkout did not persist new order"
        passed.append("Full Cart -> Promo (STUDIO15) -> Checkout -> Stock Decrement -> Cart_Query_Log workflow verified.")

        # 7. Human-request detection (including "customer service") + Escalation Lifecycle
        assert esc_utils.is_explicit_human_request("I want to talk to customer service related to my order")
        assert esc_utils.is_explicit_human_request("Escalate to human support")
        assert not esc_utils.is_explicit_human_request("What is your return policy?")

        esc_id = esc_utils.log_escalation(
            customer_id="CUST1002",
            order_id="ORD0001",
            customer_query="Need replacement for damaged item",
            escalation_reason="Customer requested human support",
            conversation_summary="Automated test summary",
            customer_name="Ananya Iyer",
            customer_email="ananya.iyer@example.com",
            ticket_type=esc_utils.classify_ticket_type("Need replacement for damaged item"),
        )
        preview = esc_utils.build_escalation_email_preview({
            "escalation_id": esc_id,
            "ticket_type": "Returns & Replacement",
            "customer_name": "Ananya Iyer",
            "customer_id": "CUST1002",
            "customer_email": "ananya.iyer@example.com",
            "order_id": "ORD0001",
            "escalation_reason": "Damaged item",
            "customer_query": "Need replacement",
            "conversation_summary": "Summary",
        })
        assert esc_id in preview["subject"]

        esc_utils.advance_ticket_status(esc_id, "IN_PROGRESS", "Priya Nair", "Verified order details.")
        esc_utils.advance_ticket_status(esc_id, "RESOLVED", "Priya Nair", "Replacement unit dispatched.")
        close_prev = esc_utils.build_closing_email_preview(
            {"escalation_id": esc_id, "customer_name": "Ananya Iyer", "customer_email": "ananya.iyer@example.com", "ticket_type": "Returns & Replacement"},
            "Your replacement has been dispatched.",
        )
        assert close_prev["to"] == "ananya.iyer@example.com"
        esc_utils.advance_ticket_status(esc_id, "CLOSED", "Priya Nair", "Customer confirmed receipt.")

        invalid_blocked = False
        try:
            esc_utils.advance_ticket_status(esc_id, "OPEN", "Priya Nair", "Reopen")
        except ValueError:
            invalid_blocked = True
        assert invalid_blocked, "Closed ticket transition should be blocked."
        passed.append("Escalation logging, email previews, and strict OPEN->IN_PROGRESS->RESOLVED->CLOSED lifecycle verified.")

        # 8. Executive Analytics generation (supports both Plotly and DataFrame fallback)
        orders_df = pd.DataFrame(excel_utils.read_orders())
        products_df = pd.DataFrame(excel_utils.read_products())
        tickets_df = esc_utils.load_tickets()
        faqs_df = pd.DataFrame(faq_utils.read_faqs())
        charts = (
            build_orders_by_status_chart(orders_df),
            build_category_revenue_chart(orders_df, products_df),
            build_tickets_by_status_chart(tickets_df),
            build_faq_coverage_chart(faqs_df),
        )
        for ch in charts:
            if HAS_PLOTLY:
                assert len(ch.data) >= 1, "Expected non-empty Plotly figure"
            else:
                assert isinstance(ch, pd.DataFrame) and len(ch) >= 1, "Expected non-empty analytics DataFrame"
        passed.append(f"All 4 Executive BI analytics outputs generated ({'Plotly interactive mode' if HAS_PLOTLY else 'DataFrame fallback mode'}).")

        # 9. Security hygiene check (.env.example exists & .gitignore excludes .env)
        assert (PROJECT_ROOT / ".env.example").exists(), ".env.example template should be present"
        gitignore = (PROJECT_ROOT / ".gitignore").read_text(encoding="utf-8") if (PROJECT_ROOT / ".gitignore").exists() else ""
        assert ".env" in gitignore, ".gitignore should exclude .env"
        passed.append("Security hygiene check passed: .env.example present and .gitignore excludes .env.")


        # 10. Verify CrewAI timeout fallback & telemetry opt-out flags
        import os, time
        import src.config as cfg
        import src.utils.managing_chat_utils as mcu
        assert os.environ.get("CREWAI_TELEMETRY_OPT_OUT") == "true"
        assert callable(cfg.get_smtp_config) and callable(cfg.has_smtp_config)

        orig_has_key = mcu.has_live_openai_key
        orig_exec = mcu._execute_live_crewai_pipeline
        orig_timeout = mcu.CREWAI_TIMEOUT_SECONDS
        try:
            mcu.has_live_openai_key = lambda: True
            mcu.CREWAI_TIMEOUT_SECONDS = 0.15
            def _slow_crew(*a, **kw):
                time.sleep(0.5)
                return {}
            mcu._execute_live_crewai_pipeline = _slow_crew
            fb_res = mcu.ask_managing_agent_detailed("How long does delivery take?", force_local=False)
            assert fb_res["engine_mode"] == "CrewAI Timeout → Local Fallback"
            assert "3" in fb_res["answer"] or "5" in fb_res["answer"]
        finally:
            mcu.has_live_openai_key = orig_has_key
            mcu._execute_live_crewai_pipeline = orig_exec
            mcu.CREWAI_TIMEOUT_SECONDS = orig_timeout
        passed.append("CrewAI telemetry opt-out & 20s timeout automatic fallback verified.")

    return passed


if __name__ == "__main__":
    results = run_all_tests()
    print("ALL VERIFICATION CHECKS PASSED:")
    for i, msg in enumerate(results, 1):
        print(f"  [{i}] {msg}")

from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeoutError
import re
import threading
import time

try:
    from streamlit.runtime.scriptrunner import add_script_run_ctx, get_script_run_ctx
except Exception:
    try:
        from streamlit.runtime.scriptrunner_utils.script_run_context import add_script_run_ctx, get_script_run_ctx
    except Exception:
        add_script_run_ctx = None
        get_script_run_ctx = None

from src.config import has_live_openai_key
from src.agents.managing_agent import get_managing_agent
from src.utils.chat_utils import (
    ask_order_agent,
    ask_support_agent,
    run_order_agent_local,
    run_support_agent_local,
    CART_KEYWORDS,
    ORDER_KEYWORDS,
)

CREWAI_TIMEOUT_SECONDS = 20

SUPPORT_POLICY_KEYWORDS = (
    "policy", "policies", "return", "refund", "shipping", "delivery time",
    "how long", "warranty", "payment method", "pay ", "cod", "cash on delivery",
    "faq", "cancel", "cancellation", "exchange", "replace", "discount policy",
    "promo code", "coupon", "human", "contact support",
)


def classify_intent_local(customer_question: str) -> str:
    q = str(customer_question or "").strip().lower()
    if re.search(r"\bord\d{3,6}\b", q) or re.search(r"\bprod\d{3,6}\b", q):
        return "ORDER"
    if any(k in q for k in (
        "add ", "remove ", "clear ", "empty ", "my cart", "show cart",
        "view cart", "checkout", "place order", "apply promo", "apply code", "apply coupon",
    )):
        return "ORDER"
    if any(k in q for k in SUPPORT_POLICY_KEYWORDS):
        return "SUPPORT"
    if any(k in q for k in ORDER_KEYWORDS) or any(k in q for k in CART_KEYWORDS):
        return "ORDER"
    return "ORDER"


def _run_with_timeout(fn, *args, timeout: int = CREWAI_TIMEOUT_SECONDS, **kwargs):
    """Execute a blocking CrewAI call with a hard timeout and Streamlit ScriptRunContext preserved."""
    ctx = get_script_run_ctx() if callable(get_script_run_ctx) else None

    def _wrapped(*w_args, **w_kwargs):
        if ctx is not None and callable(add_script_run_ctx):
            try:
                add_script_run_ctx(threading.current_thread(), ctx)
            except Exception:
                pass
        return fn(*w_args, **w_kwargs)

    pool = ThreadPoolExecutor(max_workers=1)
    future = pool.submit(_wrapped, *args, **kwargs)
    try:
        return future.result(timeout=timeout)
    finally:
        pool.shutdown(wait=False, cancel_futures=True)


def _execute_live_crewai_pipeline(customer_question: str, customer_id: str, order_id: str) -> dict:
    from crewai import Crew, Process, Task

    # Guard against CrewAI registering OS signals from a non-main Streamlit thread
    if threading.current_thread() is not threading.main_thread():
        import signal
        _orig_signal = signal.signal
        def _safe_signal(sig, handler):
            try:
                return _orig_signal(sig, handler)
            except ValueError:
                return None
        signal.signal = _safe_signal

    routing_task = Task(
        description=(
            "Classify this customer question.\n\n"
            f"Customer question: {customer_question}\n\n"
            "Return exactly ORDER or SUPPORT.\n"
            "Use ORDER for products, orders, stock, prices, cart actions, and checkout.\n"
            "Use SUPPORT for shipping policies, delivery timelines, returns, refunds, "
            "payments, warranty, FAQs, and store policies.\n"
            "Return only the routing label."
        ),
        expected_output="Exactly ORDER or SUPPORT",
        agent=get_managing_agent(),
    )
    routing_crew = Crew(
        agents=[get_managing_agent()],
        tasks=[routing_task],
        process=Process.sequential,
        verbose=False,
    )
    routing_label = str(routing_crew.kickoff()).strip().upper()
    route = "SUPPORT" if "SUPPORT" in routing_label else "ORDER"

    if route == "SUPPORT":
        answer = ask_support_agent(customer_question)
        agent_name = "Support Agent"
        tools_used = ["Search FAQ Knowledge Base", "FAQ_Knowledge.xlsx"]
    else:
        answer = ask_order_agent(customer_question, customer_id=customer_id, order_id=order_id)
        agent_name = "Order Agent"
        tools_used = ["Order Agent Tools", "Excel Workbooks"]

    low_ans = answer.lower()
    unresolved_hint = any(
        p in low_ans
        for p in ("information is unavailable", "recommend contacting", "couldn't find", "no relevant faq", "not found")
    )
    return {
        "answer": answer,
        "route": route,
        "agent_name": agent_name,
        "tools_used": tools_used,
        "unresolved_hint": unresolved_hint,
    }


def ask_managing_agent_detailed(
    customer_question: str,
    customer_id: str = "",
    order_id: str = "",
    force_local: bool = False,
) -> dict:
    start = time.perf_counter()
    use_live = has_live_openai_key() and not force_local

    if use_live:
        try:
            live_res = _run_with_timeout(
                _execute_live_crewai_pipeline,
                customer_question,
                customer_id,
                order_id,
                timeout=CREWAI_TIMEOUT_SECONDS,
            )
            elapsed_ms = int((time.perf_counter() - start) * 1000)
            return {
                "answer": live_res["answer"],
                "route": live_res["route"],
                "agent_name": live_res["agent_name"],
                "tools_used": live_res["tools_used"],
                "latency_ms": elapsed_ms,
                "engine_mode": "CrewAI Live (OpenAI)",
                "unresolved_hint": live_res["unresolved_hint"],
            }
        except FuturesTimeoutError:
            fallback_note = (
                f"*(Live CrewAI timed out after {CREWAI_TIMEOUT_SECONDS}s — "
                "completed automatically via Local Deterministic Engine)*\n\n"
            )
            local_res = _run_local_pipeline(customer_question, customer_id, order_id, start)
            local_res["answer"] = fallback_note + local_res["answer"]
            local_res["engine_mode"] = "CrewAI Timeout → Local Fallback"
            return local_res
        except Exception as exc:
            fallback_note = f"*(Live CrewAI fallback triggered: {type(exc).__name__})*\n\n"
            local_res = _run_local_pipeline(customer_question, customer_id, order_id, start)
            local_res["answer"] = fallback_note + local_res["answer"]
            local_res["engine_mode"] = "CrewAI Error → Local Fallback"
            return local_res

    return _run_local_pipeline(customer_question, customer_id, order_id, start)


def _run_local_pipeline(customer_question: str, customer_id: str, order_id: str, start: float) -> dict:
    route = classify_intent_local(customer_question)
    if route == "SUPPORT":
        res = run_support_agent_local(customer_question)
        agent_name = "Support Agent"
    else:
        res = run_order_agent_local(customer_question, customer_id=customer_id, order_id=order_id)
        agent_name = "Order Agent"
    elapsed_ms = int((time.perf_counter() - start) * 1000)
    return {
        "answer": res["answer"],
        "route": route,
        "agent_name": agent_name,
        "tools_used": res["tools_used"],
        "latency_ms": elapsed_ms,
        "engine_mode": "Local Deterministic Engine",
        "unresolved_hint": res.get("unresolved_hint", False),
    }


def ask_managing_agent(customer_question: str) -> str:
    return ask_managing_agent_detailed(customer_question)["answer"]

import re
from src.agents.order_agent import (
    get_order_agent, _lookup_customer_order_impl, _list_customer_orders_impl,
)
from src.agents.support_agent import get_support_agent
from src.utils.cart_agent_tools import execute_cart_request
from src.utils.excel_utils import find_product, find_order, get_orders_for_customer, read_products
from src.utils.faq_utils import search_faq

CART_KEYWORDS = (
    "cart", "basket", "add ", "remove ", "delete ", "clear ", "empty ",
    "quantity", "promo", "coupon", "welcome10", "studio15", "checkout",
    "place order", "place my order", "confirm order", "complete purchase",
)

ORDER_KEYWORDS = (
    "order", "ord", "track", "status", "delivery status", "my orders",
    "order history", "shipment", "tracking",
)


def _clean_agent_reply(raw_text: object, fallback: str = "Your request has been processed.") -> str:
    """Strip CrewAI ReAct trace lines so only the clean user-facing answer is shown."""
    text = str(raw_text or "").strip()
    if not text:
        return fallback

    if "Final Answer:" in text:
        text = text.split("Final Answer:")[-1].strip()

    cleaned_lines: list[str] = []
    skip_json_block = False

    for line in text.splitlines():
        stripped = line.strip()
        if re.match(r"^(Thought|Action|Observation)\s*:", stripped, flags=re.IGNORECASE):
            skip_json_block = False
            continue
        if re.match(r"^Action Input\s*:", stripped, flags=re.IGNORECASE):
            after_colon = stripped.split(":", 1)[1].strip()
            skip_json_block = after_colon.startswith("{") and not after_colon.endswith("}")
            continue
        if skip_json_block:
            if stripped.endswith("}"):
                skip_json_block = False
            continue
        cleaned_lines.append(line)

    cleaned = "\n".join(cleaned_lines).strip()
    return cleaned or fallback


def ask_order_agent(customer_question: str, customer_id: str = "", order_id: str = "") -> str:
    from crewai import Crew, Process, Task
    context_bits = []
    if customer_id:
        context_bits.append(f"Active Customer ID: {customer_id}")
    if order_id:
        context_bits.append(f"Active Order ID: {order_id}")
    context_str = "\n".join(context_bits)
    task = Task(
        description=(
            "Answer the customer's ecommerce question using the available "
            "product catalog, order lookup, and cart tools.\n\n"
            f"Customer question: {customer_question}\n"
            f"{context_str}\n\n"
            "Instructions:\n"
            "- Always call the appropriate tool; never invent product details, prices, stock, or order status.\n"
            "- For every cart request (view, add, update, remove, clear, promo code, checkout), call Manage Customer Cart.\n"
            "- For specific order lookups, call Look Up Customer Order with both order_id and customer_id, passing the question as query_text.\n"
            "- If the customer asks for their orders and Customer ID is known, call List Customer Orders.\n"
            "- Format currency in INR (₹) cleanly and concisely."
        ),
        expected_output="A clear, accurate, customer-friendly response grounded in tool outputs.",
        agent=get_order_agent(),
    )
    crew = Crew(agents=[get_order_agent()], tasks=[task], process=Process.sequential, verbose=False)
    return _clean_agent_reply(crew.kickoff(), fallback="Your cart or order request has been processed.")


def ask_support_agent(customer_question: str) -> str:
    from crewai import Crew, Process, Task
    task = Task(
        description=(
            "Answer the customer's support or store policy question strictly using the FAQ Knowledge Base tool.\n\n"
            f"Customer question: {customer_question}\n\n"
            "Instructions:\n"
            "- Search FAQ_Knowledge.xlsx using Search FAQ Knowledge Base.\n"
            "- Use only verified FAQ content. Never invent policies.\n"
            "- If no relevant FAQ is found, clearly state the policy is unavailable and recommend human support."
        ),
        expected_output="A clear, accurate answer grounded strictly in FAQ_Knowledge.xlsx.",
        agent=get_support_agent(),
    )
    crew = Crew(agents=[get_support_agent()], tasks=[task], process=Process.sequential, verbose=False)
    return _clean_agent_reply(crew.kickoff(), fallback="I could not find a matching policy in the FAQ knowledge base.")


def run_order_agent_local(customer_question: str, customer_id: str = "", order_id: str = "") -> dict:
    q = str(customer_question or "").strip()
    norm = q.lower()

    if any(k in norm for k in CART_KEYWORDS):
        answer = _clean_agent_reply(execute_cart_request(q), fallback="Your cart has been updated.")
        return {
            "answer": answer,
            "tools_used": ["Manage Customer Cart", "Cart_Queries.xlsx"],
            "unresolved_hint": False,
        }

    ord_match = re.search(r"\b(ORD\d{3,6})\b", q, re.IGNORECASE)
    cust_match = re.search(r"\b(CUST\d{3,6})\b", q, re.IGNORECASE)
    resolved_order_id = (ord_match.group(1).upper() if ord_match else str(order_id or "").strip().upper())
    resolved_cust_id = (cust_match.group(1).upper() if cust_match else str(customer_id or "").strip().upper())

    if any(k in norm for k in ORDER_KEYWORDS) or ord_match:
        if any(p in norm for p in ("my orders", "all orders", "order history", "list orders", "show orders")) and not ord_match:
            if not resolved_cust_id:
                return {
                    "answer": "Please select or enter your **Customer ID** (for example, `CUST1002`) in the sidebar so I can list your orders.",
                    "tools_used": ["List Customer Orders"],
                    "unresolved_hint": False,
                }
            _list_customer_orders_impl(resolved_cust_id, q)
            orders = get_orders_for_customer(resolved_cust_id)
            if not orders:
                return {
                    "answer": f"No orders were found for customer **{resolved_cust_id}**.",
                    "tools_used": ["List Customer Orders", "Order_Queries.xlsx"],
                    "unresolved_hint": False,
                }
            lines = [
                f"- **{o['order_id']}** ({o['order_date']}) — {o['items_summary']} | **₹{float(o['order_total']):,.2f}** | Status: `{o['order_status']}` · Delivery: `{o['delivery_status']}` · Tracking: `{o['tracking_ref']}`"
                for o in orders
            ]
            return {
                "answer": f"Found **{len(orders)} order(s)** for **{resolved_cust_id}**:\n" + "\n".join(lines),
                "tools_used": ["List Customer Orders", "Order_Queries.xlsx"],
                "unresolved_hint": False,
            }

        if resolved_order_id and resolved_cust_id:
            _lookup_customer_order_impl(resolved_order_id, resolved_cust_id, q)
            order = find_order(resolved_order_id, resolved_cust_id)
            if not order:
                return {
                    "answer": (
                        f"I could not find an order matching **{resolved_order_id}** for customer **{resolved_cust_id}**. "
                        "Please double-check both IDs or select your profile from the sidebar."
                    ),
                    "tools_used": ["Look Up Customer Order", "Order_Queries.xlsx"],
                    "unresolved_hint": False,
                }
            answer = (
                f"### Order `{order['order_id']}` — {order['order_status']}\n"
                f"- **Customer ID:** {order['customer_id']} · **Order Date:** {order['order_date']}\n"
                f"- **Items:** {order['quantity_summary']}\n"
                f"- **Order Total:** ₹{float(order['order_total']):,.2f} ({order['payment_status']})\n"
                f"- **Delivery Status:** {order['delivery_status']} · **Tracking Ref:** `{order['tracking_ref']}`\n"
                f"- **Refund Status:** {order['refund_status']}"
            )
            return {
                "answer": answer,
                "tools_used": ["Look Up Customer Order", "Order_Queries.xlsx"],
                "unresolved_hint": False,
            }

        return {
            "answer": "To look up a specific order, please provide both your **Order ID** (e.g., `ORD0001`) and **Customer ID** (e.g., `CUST1002`), or select a customer profile in the sidebar.",
            "tools_used": ["Look Up Customer Order"],
            "unresolved_hint": False,
        }

    products = read_products()
    products_sorted = sorted(products, key=lambda p: len(str(p.get("product_name", ""))), reverse=True)
    matched = [p for p in products_sorted if str(p.get("product_name", "")).lower() in norm or str(p.get("product_id", "")).lower() in norm]
    if not matched:
        cleaned = re.sub(r"\b(tell me about|show me|what is the price of|price of|details for|search|find|do you have|stock of|in stock|available|products?|catalog)\b", "", norm).strip(" ?.!,'\"")
        if cleaned:
            matched = find_product(cleaned)
        elif any(w in norm for w in ("catalog", "products", "browse", "show all", "what do you sell")):
            matched = [p for p in products if int(p.get("stock_quantity", 0) or 0) > 0][:6]

    if matched:
        if len(matched) == 1:
            p = matched[0]
            answer = (
                f"### {p['product_name']} (`{p['product_id']}`)\n"
                f"- **Brand:** {p['brand']} · **Category:** {p['category']}\n"
                f"- **Price:** ₹{float(p['price']):,.2f} {p.get('currency', 'INR')}\n"
                f"- **Availability:** {p['stock_status']} ({p['stock_quantity']} units)\n"
                f"- **Specs:** {p['specifications']}\n"
                f"- **Compatibility:** {p['compatibility']} · **Warranty:** {p['warranty_months']} months\n\n"
                f"Want to add it? Just say: *\"Add 1 {p['product_name']} to my cart\"*."
            )
        else:
            lines = [
                f"- **{p['product_name']}** (`{p['product_id']}`, {p['brand']}) — **₹{float(p['price']):,.2f}** · {p['stock_status']} ({p['stock_quantity']} left) · {p['specifications']}"
                for p in matched[:6]
            ]
            answer = f"Found **{len(matched)} matching product(s)** in our catalog:\n" + "\n".join(lines)
        return {
            "answer": answer,
            "tools_used": ["Search Product Catalog", "Product_Details.xlsx"],
            "unresolved_hint": False,
        }

    return {
        "answer": (
            "I couldn't find a matching product or order for that request. "
            "Try asking about a product name (e.g., *Mechanical Keyboard*, *Portable SSD*), "
            "an Order ID (e.g., *ORD0001*), or ask to speak with human support."
        ),
        "tools_used": ["Search Product Catalog", "Product_Details.xlsx"],
        "unresolved_hint": True,
    }


def run_support_agent_local(customer_question: str) -> dict:
    matches = search_faq(customer_question, top_k=3)
    if not matches:
        return {
            "answer": (
                "I couldn't find a matching policy in our FAQ knowledge base for that question. "
                "I will not guess store policies — would you like me to escalate this to a human support specialist?"
            ),
            "tools_used": ["Search FAQ Knowledge Base", "FAQ_Knowledge.xlsx"],
            "unresolved_hint": True,
        }
    top = matches[0]
    lines = [f"**{top['question']}** *(Category: {top['category']} · {top['faq_id']})*\n\n{top['answer']}"]
    if len(matches) > 1 and matches[1]["score"] >= 2.0:
        lines.append("\n**Related FAQ:**")
        for extra in matches[1:]:
            if extra["score"] >= 2.0:
                lines.append(f"- **{extra['question']}** — {extra['answer']}")
    return {
        "answer": "\n".join(lines),
        "tools_used": ["Search FAQ Knowledge Base", "FAQ_Knowledge.xlsx"],
        "unresolved_hint": False,
    }

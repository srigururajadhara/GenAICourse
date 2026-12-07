from datetime import datetime
import os
import uuid

try:
    from crewai.tools import tool
except ImportError:
    def tool(*args, **kwargs):
        def _dec(fn):
            return fn
        return _dec

from src.config import OPENAI_API_KEY, OPENAI_MODEL, has_live_openai_key
from src.utils.excel_utils import (
    find_product, find_order, get_orders_for_customer, append_order_query,
)
from src.utils.cart_agent_tools import manage_customer_cart


def _search_product_impl(search_text: str) -> str:
    products = find_product(search_text)
    if not products:
        return "No matching product found in the product catalog."
    return str(products[:8])


def _lookup_customer_order_impl(order_id: str, customer_id: str, query_text: str = "") -> str:
    order = find_order(order_id, customer_id)
    append_order_query({
        "query_id": "OQ-" + uuid.uuid4().hex[:10].upper(),
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "customer_id": customer_id,
        "order_id": order_id,
        "query_text": query_text or f"Order lookup for {order_id}",
        "query_type": "ORDER_LOOKUP",
        "agent_route": "Order Agent",
        "resolution_status": "FOUND" if order else "NOT_FOUND",
    })
    if not order:
        return "No matching order was found for the provided order ID and customer ID."
    return str(order)


def _list_customer_orders_impl(customer_id: str, query_text: str = "") -> str:
    orders = get_orders_for_customer(customer_id)
    append_order_query({
        "query_id": "OQ-" + uuid.uuid4().hex[:10].upper(),
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "customer_id": customer_id,
        "order_id": ", ".join(str(o.get("order_id", "")) for o in orders[:5]),
        "query_text": query_text or f"List orders for {customer_id}",
        "query_type": "ORDER_LIST",
        "agent_route": "Order Agent",
        "resolution_status": "FOUND" if orders else "NOT_FOUND",
    })
    if not orders:
        return f"No orders found for customer {customer_id}."
    return str(orders)


@tool("Search Product Catalog")
def search_product(search_text: str) -> str:
    """Search the Excel product catalog by product name, product ID, brand, or category."""
    return _search_product_impl(search_text)


@tool("Look Up Customer Order")
def lookup_customer_order(order_id: str, customer_id: str, query_text: str = "") -> str:
    """Look up a specific order using both order ID and customer ID and log the query to Order_Queries.xlsx."""
    return _lookup_customer_order_impl(order_id, customer_id, query_text)


@tool("List Customer Orders")
def list_customer_orders(customer_id: str, query_text: str = "") -> str:
    """List all orders placed by a given customer ID and log the lookup to Order_Queries.xlsx."""
    return _list_customer_orders_impl(customer_id, query_text)


_order_agent = None


def get_order_agent():
    global _order_agent
    if _order_agent is not None:
        return _order_agent
    if not has_live_openai_key():
        raise ValueError("OPENAI_API_KEY is missing or placeholder.")
    os.environ["OPENAI_API_KEY"] = OPENAI_API_KEY
    from crewai import Agent
    _order_agent = Agent(
        role="Ecommerce Order and Product Support Agent",
        goal="Handle product catalog, order status, and cart actions using the Excel workbooks and session cart tool.",
        backstory=(
            "You are the Order & Product specialist for Support Studio. "
            "Always ground your answers in the product catalog, order workbook, and cart-session tool. "
            "Never invent prices, stock quantities, or order statuses."
        ),
        tools=[search_product, lookup_customer_order, list_customer_orders, manage_customer_cart],
        llm=OPENAI_MODEL,
        allow_delegation=False,
        max_iter=4,
        verbose=False,
    )
    return _order_agent

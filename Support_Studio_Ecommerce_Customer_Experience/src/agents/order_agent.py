
import os

from crewai import Agent
from crewai.tools import tool
from datetime import datetime
import uuid

from src.config import OPENAI_API_KEY
from src.utils.excel_utils import find_product, find_order, append_order_query
from src.utils.cart_agent_tools import manage_customer_cart


# Ensure CrewAI can access the API key loaded from .env
os.environ["OPENAI_API_KEY"] = OPENAI_API_KEY


@tool("Search Product Catalog")
def search_product(search_text: str) -> str:
    """Search the Excel product catalog by product name or product ID."""
    products = find_product(search_text)

    if not products:
        return "No matching product found in the product catalog."

    return str(products)


@tool("Look Up Customer Order")
def lookup_customer_order(order_id: str, customer_id: str, query_text: str = "") -> str:
    """Look up an order using both order ID and customer ID. Return order details including the matched demo customer's name/email, and log the query."""
    order = find_order(order_id, customer_id)
    append_order_query({
        "query_id": "OQ-" + uuid.uuid4().hex[:10].upper(),
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "customer_id": customer_id,
        "order_id": order_id,
        "customer_name": order.get("customer_name", "") if order else "",
        "customer_email": order.get("customer_email", "") if order else "",
        "query_text": query_text or f"Order lookup for {order_id}",
        "query_type": "ORDER_LOOKUP",
        "agent_route": "Order Agent",
        "resolution_status": "FOUND" if order else "NOT_FOUND",
    })

    if not order:
        return (
            "No matching order was found for the provided "
            "order ID and customer ID."
        )

    return str(order)


order_agent = Agent(
    role="Ecommerce Order and Product Support Agent",
    goal=(
        "Handle product, order, and cart queries using the product catalog, order workbook, and current customer cart session."
    ),
    backstory=(
        "You are a customer support agent for a fictional ecommerce store. "
        "You use the product catalog, order workbook, and cart-session tool as your source of truth. "
        "You never invent product prices, specifications, stock information, "
        "or order statuses. For order lookup, you require both the order ID "
        "and customer ID. After a successful match, include the customer_name and customer_email from the matched row along with order status and delivery details. If no matching record is found, clearly say so."
    ),
    tools=[
        search_product,
        lookup_customer_order,
        manage_customer_cart,
    ],
    llm="openai/gpt-4o-mini",
    allow_delegation=False,
    max_iter=3,
    verbose=False,
)


import os

from crewai import Agent
from crewai.tools import tool

from src.config import OPENAI_API_KEY
from src.utils.excel_utils import find_product, find_order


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
def lookup_customer_order(order_id: str, customer_id: str) -> str:
    """Look up an order using both its order ID and customer ID."""
    order = find_order(order_id, customer_id)

    if not order:
        return (
            "No matching order was found for the provided "
            "order ID and customer ID."
        )

    return str(order)


order_agent = Agent(
    role="Ecommerce Order and Product Support Agent",
    goal=(
        "Help customers find accurate product information and "
        "retrieve their order details using the available Excel data."
    ),
    backstory=(
        "You are a customer support agent for a fictional ecommerce store. "
        "You use the product catalog and order workbook as your source of truth. "
        "You never invent product prices, specifications, stock information, "
        "or order statuses. For order lookup, you require both the order ID "
        "and customer ID. If no matching record is found, clearly say so."
    ),
    tools=[
        search_product,
        lookup_customer_order,
    ],
    llm="openai/gpt-4o-mini",
    allow_delegation=False,
    max_iter=3,
    verbose=False,
)

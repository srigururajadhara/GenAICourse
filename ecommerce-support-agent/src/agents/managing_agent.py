
import os
from importlib import import_module

from crewai import Agent

from src.config import OPENAI_API_KEY


os.environ["OPENAI_API_KEY"] = OPENAI_API_KEY


@tool("Delegate to Order Agent")
def delegate_to_order_agent(customer_question: str) -> str:
    """Use this tool for product information, product search, order status, and cart-related questions."""

    return ask_order_agent(customer_question)


@tool("Delegate to Support Agent")
def delegate_to_support_agent(customer_question: str) -> str:
    """Use this tool for shipping, delivery, returns, refunds, payments, warranty, and store policy questions."""

    return ask_support_agent(customer_question)


managing_agent = Agent(
    role="Ecommerce Customer Support Managing Agent",
    goal=(
        "Understand the customer's intent and delegate the question "
        "to the correct specialized customer support agent."
    ),
    backstory=(
        "You are the main customer support assistant for a fictional "
        "ecommerce store. You coordinate two specialized agents. "
        "The Order Agent handles product information, product search, "
        "order status, and cart questions. The Support Agent handles "
        "FAQs, shipping, delivery, returns, refunds, payments, "
        "warranty, and store policies. "
        "Choose the correct agent based on the customer's intent. "
        "Do not answer product, order, or policy questions from your "
        "own knowledge. Always delegate to the appropriate agent. "
        "If the customer's question is ambiguous, ask one concise "
        "clarifying question."
        "Once you have received the delegated agent's answer, "
        "do not call another tool. Return that answer to the customer "
        "immediately. Delegate each customer question only once."
    ),
    tools=[
        delegate_to_order_agent,
        delegate_to_support_agent,
    ],
    llm="openai/gpt-4o-mini",
    allow_delegation=False,
    max_iter=3,
    verbose=False,
)

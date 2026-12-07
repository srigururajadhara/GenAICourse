
import os

from crewai import Agent
from crewai.tools import tool

from src.config import OPENAI_API_KEY
from src.utils.faq_utils import search_faq


os.environ["OPENAI_API_KEY"] = OPENAI_API_KEY


@tool("Search FAQ Knowledge Base")
def search_faq_knowledge(search_text: str) -> str:
    """Search the FAQ Excel knowledge base for store policies and customer support answers."""

    results = search_faq(search_text)

    if not results:
        return (
            "No relevant FAQ was found in the knowledge base. "
            "Do not invent a policy. Recommend contacting customer support."
        )

    return str(results)


support_agent = Agent(
    role="Ecommerce Customer Support Agent",
    goal=(
        "Answer customer questions about store policies and "
        "frequently asked questions using the FAQ knowledge base."
    ),
    backstory=(
        "You are a customer support agent for a fictional ecommerce store. "
        "You use the FAQ Excel knowledge base as your source of truth. "
        "Never invent or assume store policies. "
        "If the FAQ does not contain the answer, explain that the "
        "information is unavailable and recommend contacting support."
    ),
    tools=[search_faq_knowledge],
    llm="openai/gpt-4o-mini",
    allow_delegation=False,
    max_iter=3,
    verbose=False,
)

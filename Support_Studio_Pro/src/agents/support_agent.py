import os

try:
    from crewai.tools import tool
except ImportError:
    def tool(*args, **kwargs):
        def _dec(fn):
            return fn
        return _dec

from src.config import OPENAI_API_KEY, OPENAI_MODEL, has_live_openai_key
from src.utils.faq_utils import search_faq


def _search_faq_impl(search_text: str) -> str:
    results = search_faq(search_text)
    if not results:
        return (
            "No relevant FAQ was found in the knowledge base. "
            "Do not invent a policy. Recommend contacting human support."
        )
    return str(results)


@tool("Search FAQ Knowledge Base")
def search_faq_knowledge(search_text: str) -> str:
    """Search FAQ_Knowledge.xlsx for store policies, shipping, returns, refunds, payments, warranty, and promo rules."""
    return _search_faq_impl(search_text)


_support_agent = None


def get_support_agent():
    global _support_agent
    if _support_agent is not None:
        return _support_agent
    if not has_live_openai_key():
        raise ValueError("OPENAI_API_KEY is missing or placeholder.")
    os.environ["OPENAI_API_KEY"] = OPENAI_API_KEY
    from crewai import Agent
    _support_agent = Agent(
        role="Ecommerce Customer Support Agent",
        goal="Answer customer policy and FAQ questions strictly using FAQ_Knowledge.xlsx.",
        backstory=(
            "You are the Customer Support Policy specialist for Support Studio. "
            "Use only the FAQ Excel knowledge base as your source of truth. "
            "Never invent policies. If an answer is unavailable, clearly state so and offer human support escalation."
        ),
        tools=[search_faq_knowledge],
        llm=OPENAI_MODEL,
        allow_delegation=False,
        max_iter=3,
        verbose=False,
    )
    return _support_agent

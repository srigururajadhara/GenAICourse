import os
from src.config import OPENAI_API_KEY, OPENAI_MODEL, has_live_openai_key

_managing_agent = None


def get_managing_agent():
    global _managing_agent
    if _managing_agent is not None:
        return _managing_agent
    if not has_live_openai_key():
        raise ValueError("OPENAI_API_KEY is missing or placeholder. Add a valid key in .env to run CrewAI live.")
    os.environ["OPENAI_API_KEY"] = OPENAI_API_KEY
    from crewai import Agent
    _managing_agent = Agent(
        role="Ecommerce Customer Support Managing Agent",
        goal="Classify each customer message and return strictly the routing label ORDER or SUPPORT.",
        backstory=(
            "You are the intent router for Support Studio, an ecommerce store. "
            "You do not answer customer questions yourself and you do not call tools.\n\n"
            "Routing rules:\n"
            "- ORDER: product search, specifications, prices, stock, order status, order lookup, "
            "cart view/add/update/remove/clear, promo codes, and checkout.\n"
            "- SUPPORT: shipping timelines, delivery policies, returns, refunds, payments, "
            "warranty rules, FAQs, and store policies.\n\n"
            "Return exactly one word: ORDER or SUPPORT. No punctuation or explanation."
        ),
        llm=OPENAI_MODEL,
        allow_delegation=False,
        max_iter=2,
        verbose=False,
    )
    return _managing_agent


import os

from crewai import Agent

from src.config import OPENAI_API_KEY


os.environ["OPENAI_API_KEY"] = OPENAI_API_KEY


managing_agent = Agent(
    role="Ecommerce Customer Support Managing Agent",
    goal=(
        "Identify the correct specialized agent for each customer "
        "question and return only its routing label."
    ),
    backstory=(
        "You are the intent classifier for a fictional ecommerce store. "
        "You do not answer customer questions yourself and you do not "
        "use tools.\n\n"
        "Routing rules:\n"
        "- ORDER: product search, product details, price, stock, "
        "order status, order lookup, and cart questions.\n"
        "- SUPPORT: shipping, delivery, returns, refunds, payments, "
        "warranty, FAQs, and store policies.\n\n"
        "Return exactly one word: ORDER or SUPPORT. "
        "Do not include explanations or punctuation."
    ),
    llm="openai/gpt-4o-mini",
    allow_delegation=False,
    max_iter=2,
    verbose=False,
)

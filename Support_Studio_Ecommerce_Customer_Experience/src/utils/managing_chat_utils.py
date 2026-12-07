
from crewai import Crew, Process, Task

from src.agents.managing_agent import managing_agent
from src.utils.chat_utils import (
    ask_order_agent,
    ask_support_agent,
)


def ask_managing_agent(customer_question: str) -> str:
    """Classify the question, then call the selected agent directly."""

    routing_task = Task(
        description=(
            "Classify this customer question.\n\n"
            f"Customer question: {customer_question}\n\n"
            "Return exactly ORDER or SUPPORT.\n"
            "Use ORDER for products, orders, stock, prices, and cart.\n"
            "Use SUPPORT for shipping, delivery, returns, refunds, "
            "payments, warranty, FAQs, and policies.\n"
            "Return only the routing label."
        ),
        expected_output="Exactly ORDER or SUPPORT",
        agent=managing_agent,
    )

    routing_crew = Crew(
        agents=[managing_agent],
        tasks=[routing_task],
        process=Process.sequential,
        verbose=False,
    )

    routing_result = routing_crew.kickoff()
    routing_label = str(routing_result).strip().upper()

    if "SUPPORT" in routing_label:
        return ask_support_agent(customer_question)

    if "ORDER" in routing_label:
        return ask_order_agent(customer_question)

    # Safe fallback if the classifier returns an unexpected label
    return (
        "I'm not sure which type of help you need. "
        "Could you clarify whether your question is about a "
        "product or order, or about a store policy?"
    )

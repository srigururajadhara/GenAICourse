
from crewai import Crew, Process, Task

from src.agents.order_agent import order_agent
from src.agents.support_agent import support_agent


def ask_order_agent(customer_question: str) -> str:
    """Send a customer question to the Order Agent and return its answer."""

    task = Task(
        description=(
            "Answer the customer's ecommerce question using the available "
            "product catalog and order lookup tools.\n\n"
            "Customer question: {customer_question}\n\n"
            "Instructions:\n"
            "- Use the tools when product, order, or cart data is required.\n"
            "- For every cart request, call the Manage Customer Cart tool; do not answer from assumptions.\n"
            "- Never invent product details, prices, stock, or order status.\n"
            "- For order lookup, require both order ID and customer ID and pass the customer question as query_text to the lookup tool.\n"
            "- If information is missing, ask the customer for it.\n"
            "- Give a clear, friendly, concise customer support response."
        ),
        expected_output=(
            "A clear and accurate response to the customer's question. "
            "If required information is missing, ask one concise question."
        ),
        agent=order_agent,
    )

    crew = Crew(
        agents=[order_agent],
        tasks=[task],
        process=Process.sequential,
        verbose=False,
    )

    result = crew.kickoff(
        inputs={"customer_question": customer_question}
    )

    return str(result)


def ask_support_agent(customer_question: str) -> str:
    """Send a customer FAQ question to the Support Agent."""

    task = Task(
        description=(
            "Answer the customer's ecommerce support question using "
            "the FAQ knowledge base tool.\n\n"
            f"Customer question: {customer_question}\n\n"
            "Instructions:\n"
            "- Search the FAQ knowledge base for relevant information.\n"
            "- Use only the information returned by the FAQ tool.\n"
            "- Do not invent or assume store policies.\n"
            "- If the FAQ does not answer the question, say the "
            "information is unavailable and recommend contacting support.\n"
            "- Give a clear, friendly, concise response."
        ),
        expected_output=(
            "A customer-friendly answer grounded in the FAQ knowledge base."
        ),
        agent=support_agent,
    )

    crew = Crew(
        agents=[support_agent],
        tasks=[task],
        process=Process.sequential,
        verbose=False,
    )

    result = crew.kickoff()

    return str(result)
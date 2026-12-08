import asyncio
import os

from dotenv import load_dotenv
from autogen_agentchat.agents import AssistantAgent
from autogen_agentchat.teams import SelectorGroupChat
from autogen_agentchat.conditions import (
    TextMentionTermination,
    MaxMessageTermination,
)
from autogen_ext.models.openai import OpenAIChatCompletionClient



load_dotenv()

api_key = os.getenv("OPENAI_API_KEY")

if not api_key:
    raise ValueError("OPENAI_API_KEY not found in .env file")


model_client = OpenAIChatCompletionClient(
    model="gpt-4o-mini",
    api_key=api_key,
)


# IT Department Agent
it_agent = AssistantAgent(
    name="IT_Agent",
    model_client=model_client,
    description="Handles IT issues such as laptop, VPN, email, software, network, and access problems.",
    system_message=(
        "You are the IT Support Agent of an IT company. "
        "Answer employee questions related to IT support. "
        "Provide practical troubleshooting steps. "
        "Do not answer questions belonging to other departments."
    ),
)


# HR Department Agent
hr_agent = AssistantAgent(
    name="HR_Agent",
    model_client=model_client,
    description="Handles HR questions such as salary, payslips, leave, attendance, and employee benefits.",
    system_message=(
        "You are the HR Agent of an IT company. "
        "Answer employee questions related to HR. "
        "If company-specific information is not provided, "
        "clearly say that the employee should contact HR."
    ),
)


# Accounts Department Agent
accounts_agent = AssistantAgent(
    name="Accounts_Agent",
    model_client=model_client,
    description="Handles accounts questions such as expense claims, reimbursements, invoices, and payments.",
    system_message=(
        "You are the Accounts Agent of an IT company. "
        "Answer questions related to accounts and reimbursements. "
        "Do not invent company-specific financial policies."
    ),
)


# Admin Department Agent
admin_agent = AssistantAgent(
    name="Admin_Agent",
    model_client=model_client,
    description="Handles administration questions such as office facilities, ID cards, parking, and workplace requests.",
    system_message=(
        "You are the Admin Agent of an IT company. "
        "Answer questions related to office administration and facilities."
    ),
)


# Compliance Department Agent
compliance_agent = AssistantAgent(
    name="Compliance_Agent",
    model_client=model_client,
    description="Handles compliance questions such as company policies, ethics, confidentiality, and regulatory procedures.",
    system_message=(
        "You are the Compliance Agent of an IT company. "
        "Answer compliance and policy-related questions. "
        "Do not invent official company policies. "
        "Refer employees to the Compliance team when necessary."
    ),
)


# Manager Agent
manager_agent = AssistantAgent(
    name="Manager_Agent",
    model_client=model_client,
    description="Routes employee questions to the correct department specialist.",
    
    system_message="""You are the Manager Agent of an IT company.

    Your responsibility is to route employee questions to the correct department specialist.

    Routing rules:
    - IT_Agent: Laptop, desktop, VPN, software, hardware, network, technical issues.
    - HR_Agent: Salary, payslip, salary credit date, leave, attendance, payroll queries, employee benefits, recruitment.
    - Accounts_Agent: Reimbursement, invoices, company payments, expenses, financial transactions.
    - Admin_Agent: Office facilities, ID cards, access cards, transportation, office maintenance.
    - Compliance_Agent: Company policies, regulatory requirements, audits, ethics, compliance concerns.

    Important:
    1. Always route the employee's question to the most appropriate specialist.
    2. For salary, payslip, or salary credit date questions, always choose HR_Agent.
    3. During routing, respond only with the exact routing format:
    ROUTE_TO: IT_Agent
    ROUTE_TO: HR_Agent
    ROUTE_TO: Accounts_Agent
    ROUTE_TO: Admin_Agent
    ROUTE_TO: Compliance_Agent
    4. After the specialist responds, provide a concise final answer to the employee.
    5. End the final answer with TERMINATE.
    """

)


def selector_func(messages):
    """
    Controls the sequence:
    User -> Manager -> Department Agent -> Manager
    """
    last_message = messages[-1]

    # The Manager must handle the user's question first.
    if last_message.source == "user":
        return "Manager_Agent"

    # After the Manager routes the question, select the specialist.
    if last_message.source == "Manager_Agent":
        content = last_message.to_text()

        if "ROUTE_TO: IT_Agent" in content:
            return "IT_Agent"
        elif "ROUTE_TO: HR_Agent" in content:
            return "HR_Agent"
        elif "ROUTE_TO: Accounts_Agent" in content:
            return "Accounts_Agent"
        elif "ROUTE_TO: Admin_Agent" in content:
            return "Admin_Agent"
        elif "ROUTE_TO: Compliance_Agent" in content:
            return "Compliance_Agent"

    # After the specialist answers, the Manager gives the final response.
    return "Manager_Agent"


async def main():
    termination = (
        TextMentionTermination("TERMINATE")
        | MaxMessageTermination(max_messages=8)
    )

    team = SelectorGroupChat(
        participants=[
            manager_agent,
            it_agent,
            hr_agent,
            accounts_agent,
            admin_agent,
            compliance_agent,
        ],
        model_client=model_client,
        termination_condition=termination,
        selector_func=selector_func,
        allow_repeated_speaker=True,
    )

    try:
        question = input("Employee: ").strip()

        if not question:
            print("Please enter your question.")
            return

        result = await team.run(task=question)

        print("\n--- Company Support Chatbot ---")

        for message in result.messages:
            if message.source == "user":
                continue

            content = message.content

            if isinstance(content, str):
                content = content.replace("TERMINATE", "").strip()

            print(f"\n{message.source}:")
            print(content)

    finally:
        await model_client.close()




if __name__ == "__main__":
    asyncio.run(main())


import asyncio
import os
from dotenv import load_dotenv
from autogen_agentchat.agents import AssistantAgent
from autogen_agentchat.teams import RoundRobinGroupChat
from autogen_agentchat.ui import Console
from autogen_ext.models.openai import OpenAIChatCompletionClient

# Load environment variables from .env
load_dotenv()

api_key = os.getenv("OPENAI_API_KEY")

if not api_key:
    raise ValueError("OPENAI_API_KEY not found in .env file")

# ---------- Tool definition ----------
def get_job_template(role: str) -> str:
    """Return a basic job description template for a given role."""
    templates = {
        "junior python developer": (
            "We are looking for a Junior Python Developer to join our team.\n"
            "Responsibilities include writing clean Python code, collaborating with senior engineers, "
            "and participating in code reviews.\n"
            "Requirements: 0-2 years experience, familiarity with Python, Git, and basic web frameworks."
        )
    }
    return templates.get(role.lower(), "No template found for that role.")

# ---------- Main async function ----------
async def main() -> None:
    # Model client (reads OPENAI_API_KEY from environment)
    model_client = OpenAIChatCompletionClient(model="gpt-4o-mini",api_key=api_key)

    # Agent 1: HR assistant with tool access
    hr_assistant = AssistantAgent(
        name="hr_assistant",
        model_client=model_client,
        system_message="You are an HR assistant.",
        tools=[get_job_template],  # pass the tool
    )

    # Agent 2: Reviewer that checks the output
    reviewer = AssistantAgent(
        name="reviewer",
        model_client=model_client,
        system_message="You are a senior HR manager who reviews job descriptions for clarity and compliance.",
    )

    # Team: round-robin conversation between the two agents
    team = RoundRobinGroupChat(
        participants=[hr_assistant, reviewer],
        max_turns=3,  # limit the conversation length
    )

    # Run the team on the task
    await Console(

        team.run_stream(
            task="Write a 5-line job description for a Junior Python Developer. "
                 "You may use the get_job_template tool to fetch a template. "
                 "Format the final answer as five numbered bullet points. "
                 "After drafting, ask the reviewer to check it."
        )
    )

    # Clean up
    await model_client.close()

if __name__ == "__main__":
    asyncio.run(main())
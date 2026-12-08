
import os
import asyncio

from dotenv import load_dotenv
from autogen_agentchat.agents import AssistantAgent
from autogen_agentchat.ui import Console
from autogen_ext.models.openai import OpenAIChatCompletionClient

# Load environment variables from .env
load_dotenv()

api_key = os.getenv("OPENAI_API_KEY")

if not api_key:
    raise ValueError("OPENAI_API_KEY not found in .env file")


async def main():
    # Configure the OpenAI model
    model_client = OpenAIChatCompletionClient(
        model="gpt-4o-mini",
        api_key=api_key,
    )

    # Create an AutoGen AI agent
    assistant = AssistantAgent(
        name="guru_assistant",
        model_client=model_client,
        system_message="You are a helpful AI assistant.",
    )

    # Run the agent
    await Console(
        assistant.run_stream(
            task="Hello! Introduce yourself and explain what you can do."
        )
    )

    await model_client.close()


if __name__ == "__main__":
    asyncio.run(main())

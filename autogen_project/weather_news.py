"""
Week 5 Day 2 - AutoGen Weather News Agent
"""

import asyncio
import os

from dotenv import load_dotenv
from ddgs import DDGS
from autogen_agentchat.agents import AssistantAgent
from autogen_agentchat.ui import Console
from autogen_ext.models.openai import OpenAIChatCompletionClient


def search_weather_news(city: str) -> str:
    """Search today's weather news and forecast headlines for the given city.
    Use this tool for weather news about a city, not for general trivia.
    """
    try:
        results = list(
            DDGS().news(
                query=f"{city} weather today",
                max_results=5,
            )
        )
        if not results:
            return f"No weather news results were found for {city}."

        summaries = []
        for item in results:
            summaries.append(
                f"Headline: {item.get('title', 'Untitled')}\n"
                f"Summary: {item.get('body', '')}\n"
                f"Source: {item.get('source', '')}\n"
                f"Date: {item.get('date', '')}"
            )
        return "\n\n".join(summaries)
    except Exception as exc:
        return f"Weather news search failed for {city}: {exc}"


async def main() -> None:
    load_dotenv()
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        raise ValueError(
            "OPENAI_API_KEY was not found. Add it to .env or set it "
            "as an environment variable."
        )

    city = input("Which city? ").strip()
    if not city:
        print("Please enter a city name and run the program again.")
        return

    model_client = OpenAIChatCompletionClient(
        model="gpt-4o-mini",
        api_key=api_key,
    )

    agent = AssistantAgent(
        name="weather_news",
        model_client=model_client,
        tools=[search_weather_news],
        system_message=(
            "You are a weather news assistant. Use the search_weather_news "
            "tool to find weather news for the requested city. Summarize only "
            "what is supported by the search results. Reply in exactly 3 short "
            "lines. Put each sentence on a separate line. Do not add a heading "
            "or extra text. If results are missing, say so clearly within those "
            "3 lines."
        ),
        reflect_on_tool_use=True,
    )

    try:
        await Console(
            agent.run_stream(
                task=(
                    f"Search today's weather news for {city} and summarize "
                    "the results in exactly 3 short lines."
                )
            )
        )
    finally:
        await model_client.close()


if __name__ == "__main__":
    asyncio.run(main())

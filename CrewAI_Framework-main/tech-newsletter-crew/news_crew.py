
import os
from dotenv import load_dotenv

from crewai import Agent, Task, Crew, Process
from crewai_tools import SerperDevTool


# Load API keys and configuration from .env
load_dotenv()

openai_api_key = os.getenv("OPENAI_API_KEY")
serper_api_key = os.getenv("SERPER_API_KEY")
model = os.getenv("MODEL", "openai/gpt-4o-mini")

if not openai_api_key:
    raise EnvironmentError("OPENAI_API_KEY is missing from .env")

if not serper_api_key:
    raise EnvironmentError("SERPER_API_KEY is missing from .env")

# Configure the search tool
search_tool = SerperDevTool()


# Agent 1: Tech News Researcher
researcher = Agent(
    role="Technology News Researcher",

    goal=(
        "Find today's three most important and relevant technology "
        "news stories from reliable online sources. Gather accurate "
        "headlines, sources, publication dates, and key facts."
    ),

    backstory=(
        "You are an experienced technology journalist and news researcher. "
        "You follow developments in artificial intelligence, software, "
        "cybersecurity, technology companies, and emerging innovations. "
        "You prioritize credible sources, recent developments, and "
        "fact-based reporting. You avoid outdated articles, duplicate "
        "stories, speculation, and unsupported claims."
    ),

    tools=[search_tool],
    llm=model,
    verbose=True
)

# Agent 2: Tech Newsletter Writer
writer = Agent(
    role="Technology Newsletter Editor",

    goal=(
        "Transform the researcher's findings into a clear, engaging, "
        "and informative technology newsletter containing exactly "
        "five lines."
    ),

    backstory=(
        "You are a professional technology newsletter editor. "
        "You specialize in turning complex technology news into "
        "simple, engaging, and easy-to-understand updates. "
        "You value clarity, accuracy, and concise communication. "
        "You never add information that is not supported by the "
        "research provided to you."
    ),

    llm=model,
    verbose=True
)

# Task 1: Research today's top 3 technology news stories
find_news = Task(
    description=(
        "Search the web for today's three most important technology "
        "news stories using your search tool.\n\n"
        "Focus on recent developments in artificial intelligence, "
        "software, cybersecurity, technology companies, and emerging "
        "innovations.\n\n"
        "Select three distinct stories from credible sources. "
        "Verify their publication dates and avoid outdated or duplicate "
        "news. Do not invent facts or dates."
    ),

    expected_output=(
        "A structured research report containing exactly THREE "
        "technology news stories. For each story include:\n"
        "1. Headline\n"
        "2. Source name and article URL\n"
        "3. Publication date\n"
        "4. Two or three sentences explaining the key development "
        "and why it matters.\n\n"
        "Use clear numbering from 1 to 3. Include only information "
        "supported by the sources."
    ),

    agent=researcher
)

# Task 2: Convert research into a five-line newsletter
write_newsletter = Task(
    description=(
        "Using the research report provided by the Researcher, "
        "write a concise and engaging technology newsletter.\n\n"
        "Use only the facts and stories from the research report. "
        "Do not perform additional searches or introduce unsupported "
        "information.\n\n"
        "The newsletter must contain exactly FIVE lines."
    ),

    expected_output=(
        "Exactly FIVE lines in this format:\n"
        "Tech in 5 Lines\n"
        "1. First technology news story\n"
        "2. Second technology news story\n"
        "3. Third technology news story\n"
        "Why it matters: A concise summary of the overall impact.\n\n"
        "Do not add an introduction, conclusion, extra bullets, "
        "or additional lines."
    ),

    agent=writer,
    context=[find_news]
)

# Create the two-agent crew
news_crew = Crew(
    agents=[researcher, writer],
    tasks=[find_news, write_newsletter],
    process=Process.sequential,
    verbose=True
)


# Execute the crew
if __name__ == "__main__":
    print("\n📰 Welcome to Tech in 5 Lines!")
    print("🔍 Researching today's top technology news...\n")

    try:
        result = news_crew.kickoff()

        print("\n" + "=" * 55)
        print("📰 TECH IN 5 LINES")
        print("=" * 55)
        print(result)
        print("=" * 55)

    except Exception as error:
        print(f"\nNewsletter generation failed: {error}")


import os
from dotenv import load_dotenv
from crewai import Agent, Task, Crew

# --------------------------------------------------
# 1. LOAD ENVIRONMENT VARIABLES
# --------------------------------------------------

load_dotenv()

api_key = os.getenv("OPENAI_API_KEY")
model = os.getenv("MODEL", "openai/gpt-4o-mini")

if not api_key:
    raise EnvironmentError(
        "OPENAI_API_KEY is missing. Please configure it in your .env file."
    )

# --------------------------------------------------
# 2. GET USER INPUT
# --------------------------------------------------

city = input("\n🌍 Which city would you like to explore? ").strip()

if not city:
    raise ValueError("City name cannot be empty.")

# --------------------------------------------------
# 3. CREATE TRAVEL PLANNER AGENT
# --------------------------------------------------

travel_planner = Agent(
    role="Passionate Travel Planner and Destination Explorer",

    goal=(
        "Discover and recommend exactly three memorable places "
        "in the requested city, balancing historical attractions, "
        "cultural experiences, and natural beauty while providing "
        "useful and practical travel tips."
    ),

    backstory=(
        "You are a passionate travel enthusiast who believes every "
        "destination has a unique story worth discovering. You enjoy "
        "exploring historical landmarks, cultural attractions, natural "
        "landscapes, and authentic local experiences. You understand "
        "that travellers want more than a list of famous attractions. "
        "They want to know why a place is worth visiting, what makes "
        "it memorable, and how to enjoy the experience. You provide "
        "balanced, realistic, practical, and traveller-friendly advice. "
        "You never invent current opening hours, ticket prices, or "
        "live availability."
    ),

    llm=model,
    verbose=True
)

# --------------------------------------------------
# 4. CREATE TRAVEL PLANNING TASK
# --------------------------------------------------

travel_task = Task(
    description=(
        "Plan a memorable travel experience for someone visiting {city}.\n\n"
        "Recommend exactly THREE worthwhile places to visit in {city}.\n\n"
        "Selection guidelines:\n"
        "1. Prefer a balanced mix of history, culture, and nature "
        "where suitable.\n"
        "2. Explain what makes each place special and memorable.\n"
        "3. Include one useful practical travel tip for each place.\n"
        "4. Choose real attractions relevant to the requested city.\n"
        "5. Do not invent opening hours, ticket prices, or current "
        "availability. Clearly qualify information that may change.\n"
        "6. Avoid lengthy introductions and unnecessary descriptions."
    ),

    expected_output=(
        "Exactly THREE numbered recommendations in the following format:\n\n"
        "1. Place Name\n"
        "   Category: History / Culture / Nature / Experience\n"
        "   Why visit: A concise explanation of what makes it memorable.\n"
        "   Practical tip: One useful suggestion for the traveller.\n\n"
        "Repeat the same format for recommendations 2 and 3.\n\n"
        "Finish with one short travel suggestion for the city. "
        "Do not provide additional place recommendations."
    ),

    agent=travel_planner
)

# --------------------------------------------------
# 5. CREATE CREW
# --------------------------------------------------

travel_crew = Crew(
    agents=[travel_planner],
    tasks=[travel_task],
    verbose=True
)

# --------------------------------------------------
# 6. EXECUTE THE CREW
# --------------------------------------------------

if __name__ == "__main__":

    print("\n✈️ Welcome to The Travel Explorer!")
    print(f"📍 Planning your journey to {city}...\n")

    try:
        result = travel_crew.kickoff(
            inputs={"city": city}
        )

        print("\n" + "=" * 60)
        print(f"🌍 YOUR TRAVEL PLAN: {city.upper()}")
        print("=" * 60)

        print(result)

        print("\n" + "=" * 60)
        print("Happy Exploring! ✈️")
        print("=" * 60)

    except Exception as error:
        print(f"\nTravel planning failed: {error}")
        print("Please check your API key, model configuration and connection.")

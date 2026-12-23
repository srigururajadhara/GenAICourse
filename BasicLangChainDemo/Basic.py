from dotenv import load_dotenv
from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder # <-- NEW IMPORT
from langchain_core.output_parsers import StrOutputParser
from langchain_core.chat_history import InMemoryChatMessageHistory # <-- NEW IMPORT
from langchain_core.runnables.history import RunnableWithMessageHistory # <-- NEW IMPORT

load_dotenv()

# 1. The Model and Output Parser (Same as before)
llm = ChatOpenAI(model="gpt-4o-mini")
parser = StrOutputParser()

# 2. The Updated Prompt (Now with a placeholder for memory)
prompt = ChatPromptTemplate.from_messages([
    ("system", "You are an expert translator. Help the user translate words and remember the context."),
    MessagesPlaceholder(variable_name="chat_history"), # <-- NEW: This injects past messages here!
    ("human", "{input}")
])

# 3. The Base Chain (Same as before)
base_chain = prompt | llm | parser

# 4. Memory Setup (NEW)
# This dictionary acts as our database to store chats.
memory_store = {}

# This function retrieves the memory for a specific user/session
def get_history(session_id: str):
    if session_id not in memory_store:
        memory_store[session_id] = InMemoryChatMessageHistory()
    return memory_store[session_id]

# 5. The Memory Wrapper (NEW)
# We wrap our base chain so LangChain handles saving and loading history automatically
chain_with_memory = RunnableWithMessageHistory(
    base_chain,
    get_history,
    input_messages_key="input",
    history_messages_key="chat_history"
)

# --- INTERACTIVE LOOP ---
print("🌍 Welcome to the AI Translator with MEMORY!")
print("Type 'quit' to exit.\n")

while True:
    user_input = input("You: ")
    if user_input.lower() == 'quit':
        print("Goodbye!")
        break

    # 6. Run it! (Notice we pass a 'session_id' now so it knows whose memory to use)
    result = chain_with_memory.invoke(
        {"input": user_input},
        config={"configurable": {"session_id": "my_first_session"}}
    )
    
    print(f"🤖 AI: {result}\n")
    print("-" * 40)
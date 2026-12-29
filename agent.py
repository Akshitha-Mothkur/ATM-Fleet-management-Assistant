import asyncio
import os

from dotenv import load_dotenv
from google import genai
from google.genai import types

from mcp_client import connect_to_server
from google.genai import errors

# Load environment variables
load_dotenv()

API_KEY = os.getenv("GOOGLE_API_KEY")
MODEL_NAME = os.getenv("GEMINI_MODEL")

if not API_KEY or not MODEL_NAME:
    raise ValueError("Configure API key and model in .env")


# Initialize Gemini client
client = genai.Client(api_key=API_KEY)


# Define agent instructions
SYSTEM_PROMPT = """
You are an ATM fleet management assistant.

- Use MCP tools for ATM data and operations. Never fabricate results.
- Treat historical errors as history, not confirmed current faults.
- Ask for clarification if required details are missing.
- Respond clearly, concisely and professionally.
- Create service tickets only upon explicit user request.
- Report ticket creation only if a valid ticket ID is returned.
- Never retry a declined or cancelled action.
- All data is synthetic and for demonstration only.
"""


# Create Gemini chat session
def create_chat(session, history=None):

    return client.aio.chats.create(
        model=MODEL_NAME,
        history=history,
        config=types.GenerateContentConfig(
            system_instruction=SYSTEM_PROMPT,
            tools=[session],
            temperature=0
        )
    )

# Process user request
async def run_agent(chat, user_query):

    # Track where the current conversation turn starts
    previous_length = len(chat.get_history(curated=False))

    try:

        response = await chat.send_message(user_query)

        print("\n--- MCP Tool Calls ---")

        history = chat.get_history(curated=False)

        # Display only the latest tool calls
        for message in history[previous_length:]:

            for part in message.parts or []:

                if part.function_call:

                    print("Tool:", part.function_call.name)
                    print("Arguments:", part.function_call.args)

        return response.text or "No response generated."

    except errors.APIError as e:

        if e.code == 503:
            return "Gemini is overloaded. Please try again."

        return f"Gemini API Error: {e.code} - {e.message}"


# Main conversational loop
async def main():

    print("ATM Fleet Management Assistant")
    print("Type 'exit' to stop.\n")

    # Maintain one MCP connection
    async with connect_to_server() as session:

        # Maintain one Gemini chat session
        chat = create_chat(session)

        while True:

            user_query = await asyncio.to_thread(
                input, "You: "
            )

            if user_query.lower().strip() == "exit":
                break

            if not user_query.strip():
                continue

            answer = await run_agent(chat, user_query)

            print(f"\nAssistant: {answer}\n")


if __name__ == "__main__":

    asyncio.run(main())
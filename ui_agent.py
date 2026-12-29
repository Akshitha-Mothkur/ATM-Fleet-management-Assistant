from google.genai import types
from mcp.types import ElicitResult

from agent import create_chat
from mcp_client import connect_to_server


# Temporarily decline write operations in the UI
async def web_approval(context, params):

    return ElicitResult(action="decline")


async def respond(message, history):

    history = history or []

    # Convert Gradio history into Gemini history
    gemini_history = []

    for item in history:

        role = (
            "model"
            if item["role"] == "assistant"
            else "user"
        )

        gemini_history.append(
            types.Content(
                role=role,
                parts=[
                    types.Part(text=item["content"])
                ]
            )
        )

    try:

        async with connect_to_server(
            approval_callback=web_approval
        ) as session:

            chat = create_chat(
                session,
                history=gemini_history
            )

            response = await chat.send_message(message)

            return response.text or "No response generated."

    except Exception:

        return "Unable to process the request. Please try again."
"""ATM Fleet Management — Gradio demo (local, synthetic data only).

Uses the existing service package for deterministic dashboards and the existing
Gemini + MCP client for the assistant. Approval is enforced by the MCP server's
elicitation request and answered by the browser, never by the model.
"""

import asyncio
import contextlib
import html
import inspect
import json
import logging
from pathlib import Path
import uuid

import gradio as gr
from google.genai import types
from mcp.types import ElicitResult

from agent import create_chat
from mcp_client import connect_to_server
from services import (
    get_fleet_summary,
    get_fleet_records,
    get_recent_tickets,
    get_atm_status,
    check_cash_level,
    get_atm_errors,
    get_maintenance_history,
)

logger = logging.getLogger(__name__)

# Each pending approval belongs to one browser session and one specific request.
pending_approvals = {}
busy_sessions = set()
APPROVAL_TIMEOUT = 120

CSS = Path(__file__).with_name("styles.css").read_text(encoding="utf-8")

HERO = """
<div id="hero">
  <h1>ATM Fleet Manager</h1>
  <p>Monitor devices, manage cash availability, review maintenance, and resolve
     operational issues with an MCP-powered AI assistant.</p>
  <div class="hero-meta">
    <span class="hero-tag">Synthetic demonstration data</span>
    <span class="hero-tag">Gemini + MCP</span>
    <span class="hero-tag">Local SQLite database</span>
  </div>
</div>
"""

ATM_KEYS = ["atm_id", "location", "status", "cash_balance", "cash_capacity", "cash_percentage"]
ATM_HEADERS = ["ATM ID", "Location", "Status", "Cash balance (₹)", "Capacity (₹)", "Cash %"]
CASH_KEYS = ["atm_id", "location", "cash_balance", "cash_capacity", "cash_percentage"]
CASH_HEADERS = ["ATM ID", "Location", "Cash balance (₹)", "Capacity (₹)", "Cash %"]
ERROR_KEYS = ["error_code", "description", "severity", "reported_at"]
ERROR_HEADERS = ["Error code", "Description", "Severity", "Reported at"]
MAINT_KEYS = ["service_date", "technician", "description"]
MAINT_HEADERS = ["Service date", "Technician", "Description"]
TICKET_KEYS = ["ticket_id", "atm_id", "issue", "priority", "status", "created_at"]
TICKET_HEADERS = ["Ticket ID", "ATM ID", "Issue", "Priority", "Status", "Created at"]
STATUSES = ["All", "Online", "Offline", "Under Maintenance"]


def table_rows(records, keys):
    """Use explicit column names so dictionary ordering cannot corrupt a table."""
    return [[row.get(key, "") for key in keys] for row in records]


def number(value):
    return f"{int(value or 0):,}"


def escape(value):
    return html.escape(str(value))


def overview():
    summary = get_fleet_summary()
    records = get_fleet_records()
    total = int(summary.get("total") or 0)
    online = int(summary.get("online") or 0)
    offline = int(summary.get("offline") or 0)
    maintenance = int(summary.get("maintenance") or 0)
    low_cash = sum(float(r.get("cash_percentage") or 0) < 20 for r in records)
    cash_total = sum(int(r.get("cash_balance") or 0) for r in records)
    capacity_total = sum(int(r.get("cash_capacity") or 0) for r in records)
    uptime = 100 * online / total if total else 0
    cash_pct = 100 * cash_total / capacity_total if capacity_total else 0

    cards = [
        ("Total ATMs", total, "Devices in this demo fleet", ""),
        ("Online", online, "Currently operational", "online"),
        ("Offline", offline, "Currently unavailable", "offline"),
        ("Under maintenance", maintenance, "Being serviced", "maintenance"),
    ]
    metrics = '<div class="metric-grid">' + "".join(
        f'<div class="metric {kind}"><div class="metric-label">{label}</div>'
        f'<div class="metric-value">{number(value)}</div>'
        f'<div class="metric-note">{note}</div></div>'
        for label, value, note, kind in cards
    ) + "</div>"

    statuses = [("Online", online, "#0d9488"), ("Offline", offline, "#dc4c64"),
                ("Maintenance", maintenance, "#d69a28")]
    bar = "".join(
        f'<div style="width:{100 * count / total if total else 0:.2f}%;background:{color}"></div>'
        for _, count, color in statuses
    )
    legend = "".join(
        f'<span><i style="background:{color}"></i>{label}: {number(count)}</span>'
        for label, count, color in statuses
    )
    details = f"""
    <div class="panel">
      <h3>Fleet availability</h3>
      <div class="availability-bar">{bar}</div>
      <div class="legend">{legend}</div>
      <div class="stat-list">
        <div><strong>{uptime:.1f}%</strong>Online now</div>
        <div><strong>{number(low_cash)}</strong>ATMs below 20% cash</div>
        <div><strong>{cash_pct:.1f}%</strong>Aggregate cash fill level</div>
      </div>
    </div>
    """
    return metrics, details


def filter_atms(status, search):
    search = (search or "").strip().lower()
    rows = [
        row for row in get_fleet_records()
        if (status == "All" or row["status"] == status)
        and (not search or search in str(row["atm_id"]).lower()
             or search in str(row["location"]).lower())
    ]
    return f"**{len(rows)} devices** matching your filters", table_rows(rows, ATM_KEYS)


def cash_view(threshold):
    rows = check_cash_level(threshold=float(threshold))
    total = sum(int(row.get("cash_balance") or 0) for row in rows)
    summary = (f"**{len(rows)} ATMs** below **{threshold:g}%** cash. "
               f"Combined remaining cash: **₹{number(total)}**.")
    return summary, table_rows(rows, CASH_KEYS)


def maintenance_view(atm_id):
    if not atm_id:
        return "Select an ATM to view its records.", [], []
    atm = get_atm_status(atm_id)
    if "error" in atm:
        return "ATM not found.", [], []
    errors = get_atm_errors(atm_id)
    maintenance = get_maintenance_history(atm_id)
    summary = (f"**{escape(atm_id)} · {escape(atm.get('location', ''))}**  |  "
               f"Status: **{escape(atm.get('status', 'Unknown'))}**  |  "
               f"{len(errors)} historical errors · {len(maintenance)} maintenance records")
    return summary, table_rows(errors, ERROR_KEYS), table_rows(maintenance, MAINT_KEYS)


def ticket_view(status):
    rows = get_recent_tickets()
    filtered = [r for r in rows if status == "All" or r["status"] == status]
    return (f"Showing **{len(filtered)}** of the {len(rows)} most recent tickets.",
            table_rows(filtered, TICKET_KEYS))


def refresh_all(atm_status, search, threshold, atm_id, ticket_status):
    return (*overview(), *filter_atms(atm_status, search), *cash_view(threshold),
            *maintenance_view(atm_id), *ticket_view(ticket_status))


# ----------------- Browser-based MCP approval -----------------

async def approve_ticket(token, request: gr.Request):
    return decide_ticket(token, request, True)


async def reject_ticket(token, request: gr.Request):
    return decide_ticket(token, request, False)


def decide_ticket(token, request, approved):
    item = pending_approvals.get(token)
    if not item or not request or item["session"] != request.session_hash:
        return "There is no active approval for this browser."
    future = item["future"]
    if future.done():
        return "This approval has already been answered."
    future.set_result(approved)
    return "Approved. Processing ticket..." if approved else "Declined. No write authorized."


def tool_trace(chat, past_count):
    lines = []
    for message in chat.get_history(curated=False)[past_count:]:
        for part in message.parts or []:
            if part.function_call:
                call = part.function_call
                lines.append(f"CALL {call.name}\n{json.dumps(call.args or {}, indent=2, default=str)}")
            if part.function_response:
                lines.append(f"RESULT {part.function_response.name}")
    return "\n\n".join(lines) or "No intermediate tool calls recorded for this turn."


async def chat_turn(message, saved_history, request: gr.Request):
    """One fresh MCP session per web turn, retaining user/assistant text context.

    The MCP session lives in one background task until the model finishes.
    An elicitation callback can pause that task for an explicit browser decision.
    """
    message = (message or "").strip()
    history = list(saved_history or [])
    session_id = request.session_hash if request else None
    if not message or not session_id or session_id in busy_sessions:
        return

    busy_sessions.add(session_id)
    visible = history + [{"role": "user", "content": message}]
    events = asyncio.Queue()
    active_tokens = set()

    async def browser_approval(context, params):
        # Refuse unknown elicitation requests rather than granting blanket approval.
        prompt = params.message
        schema = getattr(params, "requestedSchema", None) or {}
        if not prompt.startswith("Approve maintenance ticket creation?"):
            return ElicitResult(action="decline")
        if not isinstance(schema, dict) or "confirmed" not in schema.get("properties", {}):
            return ElicitResult(action="decline")
        token = uuid.uuid4().hex
        future = asyncio.get_running_loop().create_future()
        pending_approvals[token] = {"session": session_id, "future": future}
        active_tokens.add(token)
        await events.put(("approval", (token, prompt)))
        try:
            approved = await asyncio.wait_for(future, timeout=APPROVAL_TIMEOUT)
            if approved:
                return ElicitResult(action="accept", content={"confirmed": True})
            return ElicitResult(action="decline")
        except asyncio.TimeoutError:
            return ElicitResult(action="cancel")
        finally:
            pending_approvals.pop(token, None)
            active_tokens.discard(token)

    async def worker():
        try:
            # Pass only text conversation context, not stale session-specific tool IDs.
            gemini_history = [
                types.Content(role="model" if item["role"] == "assistant" else "user",
                              parts=[types.Part(text=item["content"])])
                for item in history
            ]
            async with connect_to_server(approval_callback=browser_approval) as session:
                chat = create_chat(session, history=gemini_history)
                past_count = len(chat.get_history(curated=False))
                response = await chat.send_message(message)
                answer = response.text or "No final response was generated."
                trace = tool_trace(chat, past_count)
            await events.put(("done", (answer, trace)))
        except Exception:
            logger.exception("Assistant request failed")
            await events.put(("done", (
                "The assistant could not complete the request. Check the terminal for details.",
                "Request failed. No successful operation is assumed.",
            )))

    def ui_values(messages, memory, trace, approval, token, decision, running):
        return (
            messages, memory, trace, approval, token, decision,
            gr.update(interactive=bool(token)), gr.update(interactive=bool(token)),
            gr.update(interactive=not running), gr.update(interactive=not running),
            gr.update(value="", interactive=not running),
        )

    task = None
    try:
        yield ui_values(visible, history, "Connecting to MCP...", "No approval pending.",
                        "", "", True)
        task = asyncio.create_task(worker())
        while True:
            kind, payload = await events.get()
            if kind == "approval":
                token, prompt = payload
                yield ui_values(visible, history, "MCP is waiting for human approval.",
                                prompt, token, "Select Approve or Reject.", True)
            else:
                answer, trace = payload
                final = visible + [{"role": "assistant", "content": answer}]
                yield ui_values(final, final, trace, "No approval pending.", "",
                                "Request completed.", False)
                break
    finally:
        for token in list(active_tokens):
            pending_approvals.pop(token, None)
        if task is not None:
            if not task.done():
                task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await task
        busy_sessions.discard(session_id)


def clear_chat():
    return [], [], "No tool calls yet.", "No approval pending.", "", "", ""


# ----------------- Interface -----------------

theme = gr.themes.Soft(primary_hue="teal", secondary_hue="slate", neutral_hue="slate")
# Gradio 6 moved CSS/theme into launch(); Gradio 5 takes them in Blocks.
launch_has_theme = "theme" in inspect.signature(gr.Blocks.launch).parameters
block_options = {} if launch_has_theme else {"theme": theme, "css": CSS}
chat_options = {"type": "messages"} if "type" in inspect.signature(gr.Chatbot).parameters else {}
atm_ids = [row["atm_id"] for row in get_fleet_records()]

with gr.Blocks(title="ATM Fleet Manager", **block_options) as demo:
    gr.HTML(HERO)
    refresh_button = gr.Button("Refresh all operational data", variant="secondary")

    with gr.Tabs(elem_id="dashboard-tabs"):
        with gr.Tab("Overview"):
            gr.Markdown("## Fleet overview")
            metrics = gr.HTML()
            availability = gr.HTML()
            gr.Markdown("Select a service tab to examine devices, cash, maintenance or tickets. "
                        "Use the AI Assistant for natural-language requests.")

        with gr.Tab("ATM Monitoring"):
            gr.Markdown("## Device monitoring")
            with gr.Row():
                status_filter = gr.Dropdown(STATUSES, value="All", label="Operational status")
                search = gr.Textbox(label="Search", placeholder="ATM ID or location")
            atm_count = gr.Markdown()
            atm_table = gr.Dataframe(headers=ATM_HEADERS, value=[], interactive=False,
                                     label="ATM fleet records")
            monitoring_refresh = gr.Button("Apply filters / Refresh", variant="secondary")

        with gr.Tab("Cash Management"):
            gr.Markdown("## Cash availability")
            threshold = gr.Slider(0, 100, value=20, step=1, label="Low-cash threshold (%)",
                                  info="Show ATMs strictly below this percentage.")
            cash_summary = gr.Markdown()
            cash_table = gr.Dataframe(headers=CASH_HEADERS, value=[], interactive=False,
                                      label="ATMs below threshold")
            cash_refresh = gr.Button("Refresh cash levels", variant="secondary")

        with gr.Tab("Maintenance & Errors"):
            gr.Markdown("## Maintenance and historical faults")
            atm_select = gr.Dropdown(atm_ids, value=atm_ids[0] if atm_ids else None,
                                     label="Select ATM")
            maintenance_summary = gr.Markdown()
            gr.Markdown("Historical errors are not necessarily the cause of the ATM's current status.")
            with gr.Row():
                error_table = gr.Dataframe(headers=ERROR_HEADERS, value=[], interactive=False,
                                           label="Reported errors")
                maintenance_table = gr.Dataframe(headers=MAINT_HEADERS, value=[], interactive=False,
                                                 label="Previous maintenance")
            maintenance_refresh = gr.Button("Refresh selected ATM", variant="secondary")

        with gr.Tab("Service Tickets"):
            gr.Markdown("## Service ticket register")
            gr.Markdown("To create a ticket, request one in the AI Assistant and approve the "
                        "proposed operation. Refresh this tab to view the saved record.")
            ticket_filter = gr.Dropdown(["All", "Open", "In Progress", "Resolved"],
                                        value="All", label="Ticket status")
            ticket_summary = gr.Markdown()
            ticket_table = gr.Dataframe(headers=TICKET_HEADERS, value=[], interactive=False,
                                        label="Most recent 20 service tickets")
            ticket_refresh = gr.Button("Refresh tickets", variant="secondary")

        with gr.Tab("AI Assistant"):
            gr.Markdown("## Operations assistant")
            with gr.Row():
                with gr.Column(scale=3):
                    chat_display = gr.Chatbot(label="Ask about the ATM fleet", height=470,
                                             elem_id="assistant-chat", **chat_options)
                    memory = gr.State([])
                    with gr.Row():
                        question = gr.Textbox(label="Your request", show_label=False,
                                              placeholder="Which ATMs are offline and low on cash?",
                                              scale=5)
                        send = gr.Button("Send", variant="primary", scale=1)
                    clear = gr.Button("Clear conversation", variant="secondary")
                    gr.Examples(
                        examples=[
                            ["Is ATM001 online?"],
                            ["Which ATMs have less than 15% cash?"],
                            ["Which offline ATMs are low on cash?"],
                            ["Show ATM005's maintenance history and errors."],
                            ["Create a high priority service ticket for ATM005 due to a network issue."],
                        ],
                        inputs=[question],
                        label="Try a request",
                    )
                with gr.Column(scale=2):
                    trace = gr.Textbox(value="No tool calls yet.", label="MCP execution trace",
                                       lines=10, interactive=False, elem_id="tool-log")
                    with gr.Group(elem_id="approval-box"):
                        gr.Markdown("### Human approval")
                        approval = gr.Textbox(value="No approval pending.",
                                              label="Proposed operation", lines=5, interactive=False)
                        approval_token = gr.State("")
                        decision = gr.Textbox(label="Decision status", interactive=False)
                        with gr.Row():
                            approve = gr.Button("Approve", variant="primary", interactive=False)
                            reject = gr.Button("Reject", variant="stop", interactive=False)

    data_inputs = [status_filter, search, threshold, atm_select, ticket_filter]
    data_outputs = [metrics, availability, atm_count, atm_table, cash_summary, cash_table,
                    maintenance_summary, error_table, maintenance_table, ticket_summary, ticket_table]

    demo.load(refresh_all, data_inputs, data_outputs)
    refresh_button.click(refresh_all, data_inputs, data_outputs)
    monitoring_refresh.click(filter_atms, [status_filter, search], [atm_count, atm_table])
    status_filter.change(filter_atms, [status_filter, search], [atm_count, atm_table])
    search.submit(filter_atms, [status_filter, search], [atm_count, atm_table])
    cash_refresh.click(cash_view, [threshold], [cash_summary, cash_table])
    threshold.release(cash_view, [threshold], [cash_summary, cash_table])
    maintenance_refresh.click(maintenance_view, [atm_select],
                              [maintenance_summary, error_table, maintenance_table])
    atm_select.change(maintenance_view, [atm_select],
                      [maintenance_summary, error_table, maintenance_table])
    ticket_refresh.click(ticket_view, [ticket_filter], [ticket_summary, ticket_table])
    ticket_filter.change(ticket_view, [ticket_filter], [ticket_summary, ticket_table])

    chat_outputs = [chat_display, memory, trace, approval, approval_token, decision,
                    approve, reject, send, clear, question]
    send.click(chat_turn, [question, memory], chat_outputs, concurrency_limit=4,
               show_progress="hidden")
    question.submit(
    chat_turn,
    [question, memory],
    chat_outputs,
    concurrency_limit=4,
    show_progress="hidden"
)
    clear.click(clear_chat, [], [chat_display, memory, trace, approval, approval_token, decision, question])

    # These decision events must run while the assistant's generator is waiting.
    approve.click(approve_ticket, [approval_token], [decision], queue=False)
    reject.click(reject_ticket, [approval_token], [decision], queue=False)

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    launch_options = {"theme": theme, "css": CSS} if launch_has_theme else {}
    demo.queue().launch(server_name="127.0.0.1", share=True, **launch_options)

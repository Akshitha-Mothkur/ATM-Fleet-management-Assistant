from mcp.server.fastmcp import FastMCP, Context
from pydantic import BaseModel

from services import (
    get_atm_status,
    list_offline_atms,
    check_cash_level,
    get_atm_errors,
    get_maintenance_history,
    create_ticket
)


# Initialize MCP server
mcp = FastMCP("ATM Fleet Management Server")


# Register read-only MCP tools
mcp.tool()(get_atm_status)
mcp.tool()(list_offline_atms)
mcp.tool()(check_cash_level)
mcp.tool()(get_atm_errors)
mcp.tool()(get_maintenance_history)


# Human approval schema
class TicketApproval(BaseModel):
    confirmed: bool


# Register write-operation MCP tool
@mcp.tool()
async def create_service_ticket(
    atm_id: str,
    issue: str,
    priority: str,
    ctx: Context
) -> dict:
    """Create a simulated ATM maintenance ticket only
    after receiving explicit human approval."""

    atm_id = atm_id.strip().upper()
    issue = issue.strip()
    priority = priority.strip().title()

    # Validate issue
    if not issue:
        return {"error": "Issue cannot be empty"}

    # Validate priority
    if priority not in ["Low", "Medium", "High", "Critical"]:
        return {"error": "Invalid priority"}

    # Validate ATM ID
    if "error" in get_atm_status(atm_id):
        return {"error": "ATM not found"}

    # Request human approval
    approval = await ctx.elicit(
        message=(
            "Approve maintenance ticket creation?\n"
            f"ATM: {atm_id}\n"
            f"Issue: {issue}\n"
            f"Priority: {priority}"
        ),
        schema=TicketApproval
    )

    # Check approval
    if approval.action != "accept":
        return {"status": "Cancelled"}

    if not approval.data or not approval.data.confirmed:
        return {"status": "Cancelled"}

    # Execute database operation
    return create_ticket(atm_id, issue, priority)


# Start MCP server
if __name__ == "__main__":
    mcp.run(transport="stdio")
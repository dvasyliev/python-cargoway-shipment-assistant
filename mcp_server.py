"""An MCP server that lets Claude Code read the client systems of the pilot
(stdio)."""

from mcp.server.mcpserver import MCPServer

from app import helpdesk
from app.tools import shipment

mcp = MCPServer("cargoway")


@mcp.tool()
def get_shipment(shipment_number: str, customer_id: str) -> dict:
    """Status, promised date and last carrier event of one shipment
    of one customer."""
    return shipment.get_shipment_status(shipment_number, customer_id)


@mcp.tool()
def list_open_tickets(customer_id: str) -> list[dict]:
    """The open help desk tickets of a customer."""
    return helpdesk.list_open_tickets(customer_id)


if __name__ == "__main__":
    mcp.run(transport="stdio")

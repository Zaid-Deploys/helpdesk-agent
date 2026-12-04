"""Minimal MCP server (JSON-RPC over stdio) for helpdesk tickets.

Protocol: initialize / tools/list / tools/call, as in the MCP spec.
Tools exposed — deliberately read/create only, no delete or update:
  - list_tickets: list recent tickets from Postgres (schema.sql) or the
    local SQLite demo DB (see db.py).
  - create_ticket: create a ticket (title, category, description).
  - get_policy: return a policy file by name (the RAG source of truth).

Run:  python mcp_server.py
Then send JSON-RPC lines on stdin, e.g.
  {"jsonrpc":"2.0","id":1,"method":"initialize","params":{}}
  {"jsonrpc":"2.0","id":2,"method":"tools/list"}
  {"jsonrpc":"2.0","id":3,"method":"tools/call","params":
    {"name":"create_ticket","arguments":{"title":"VPN reset",
     "category":"IT","description":"Cannot log in to VPN"}}}
"""
import json
import os
import sys

import db

TOOLS = [
    {"name": "list_tickets",
     "description": "List recent helpdesk tickets.",
     "inputSchema": {"type": "object",
                     "properties": {"limit": {"type": "integer"}},
                     "required": []}},
    {"name": "create_ticket",
     "description": "Create a helpdesk ticket. Category must be HR, IT, Expenses or General.",
     "inputSchema": {"type": "object",
                     "properties": {
                         "title": {"type": "string"},
                         "category": {"type": "string"},
                         "description": {"type": "string"}},
                     "required": ["title", "category", "description"]}},
    {"name": "get_policy",
     "description": "Return the text of a policy file (leave-policy.md, it-support-policy.md, expenses-policy.md, remote-work-policy.md).",
     "inputSchema": {"type": "object",
                     "properties": {"name": {"type": "string"}},
                     "required": ["name"]}},
]


def handle(req):
    method = req.get("method")
    if method == "initialize":
        return {"protocolVersion": "2024-11-05",
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "helpdesk-mcp", "version": "1.0.0"}}
    if method == "tools/list":
        return {"tools": TOOLS}
    if method == "tools/call":
        params = req.get("params", {})
        name, args = params.get("name"), params.get("arguments", {})
        if name == "list_tickets":
            return {"content": [{"type": "text",
                                 "text": json.dumps(db.list_tickets(args.get("limit", 20)))}]}
        if name == "create_ticket":
            if args.get("category") not in ("HR", "IT", "Expenses", "General"):
                return {"content": [{"type": "text", "text": "Error: category must be HR, IT, Expenses or General."}],
                        "isError": True}
            ticket_id = db.create_ticket(args["title"], args["category"], args["description"])
            return {"content": [{"type": "text",
                                 "text": json.dumps({"ticket_id": ticket_id, "status": "open"}) }]}
        if name == "get_policy":
            path = os.path.join(os.path.dirname(__file__), "policies", os.path.basename(args["name"]))
            if not os.path.exists(path):
                return {"content": [{"type": "text", "text": "Error: unknown policy file."}],
                        "isError": True}
            with open(path) as f:
                return {"content": [{"type": "text", "text": f.read()}]}
        return {"content": [{"type": "text", "text": f"Error: unknown tool {name}."}],
                "isError": True}
    return {"error": {"code": -32601, "message": f"Method not found: {method}"}}


def main():
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
            result = handle(req)
            resp = {"jsonrpc": "2.0", "id": req.get("id"), "result": result}
        except Exception as exc:  # keep the server alive on bad input
            resp = {"jsonrpc": "2.0", "id": None,
                    "error": {"code": -32603, "message": str(exc)}}
        print(json.dumps(resp), flush=True)


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""CLI demo for the helpdesk agent.

Usage:
  python app.py ask "How many paid leave days do I get?"
  python app.py demo        # run all 10 test questions, print answers
  python app.py ticket "VPN password reset" IT "Cannot log in to VPN"
                            # create a ticket via the MCP tool layer
  python app.py tickets     # list recent tickets
"""
import json
import sys

from agent import answer, mask_pii
import db


def _show(result):
    print(mask_pii(result["answer"]))
    if result.get("source"):
        print(f"\nSource: policies/{result['source']}")
    print(f"Action: {result['action']}")


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 1
    cmd = sys.argv[1]
    if cmd == "ask" and len(sys.argv) > 2:
        _show(answer(" ".join(sys.argv[2:])))
    elif cmd == "demo":
        from eval.run_eval import QUESTIONS
        for i, q in enumerate(QUESTIONS, 1):
            print(f"\n--- Q{i}: {q['question']}")
            _show(answer(q["question"]))
    elif cmd == "ticket" and len(sys.argv) == 5:
        _, _, title, category, description = sys.argv
        if category not in ("HR", "IT", "Expenses", "General"):
            print("Error: category must be HR, IT, Expenses or General.")
            return 1
        print(json.dumps({"ticket_id": db.create_ticket(title, category, description),
                          "status": "open"}))
    elif cmd == "tickets":
        print(json.dumps(db.list_tickets(), indent=2, default=str))
    else:
        print(__doc__)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

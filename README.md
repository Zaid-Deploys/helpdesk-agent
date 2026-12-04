# HR/IT Helpdesk Agent

A helpdesk agent that answers employee questions from company policy documents (RAG), creates tickets in Postgres through an MCP server, and enforces guardrails in code. A portfolio project on retrieval-grounded answering: every answer cites its source, sensitive questions are escalated to a human, and the agent refuses rather than guesses.

## What it does

- **RAG over policy documents** — `policies/` holds 4 sample policies (leave, IT support, expenses, remote work). Retrieval is TF-IDF keyword scoring over those files (`agent.py`), so every answer is grounded in a retrieved chunk and cites its source file. No embeddings service and no API key are needed, so it runs on any machine.
- **MCP to Postgres** — `mcp_server.py` is a minimal MCP server (JSON-RPC over stdio: `initialize` / `tools/list` / `tools/call`) exposing `list_tickets`, `create_ticket` and `get_policy`. Tickets live in Postgres when `DATABASE_URL` is set (schema in `schema.sql`, driver in `db.py`); without it, the same table shape is kept in a local SQLite file so the demo runs with no server.
- **Guardrails, enforced in code not in a prompt** — the same approach as my Top-Up Guard project: no answer without a retrieved, cited policy; salary/termination/disciplinary/harassment questions are escalated to a human; prompt-injection phrases are refused; unknown questions are refused rather than guessed; PII is masked in logs. Ticket creation is a tool call, never a side effect of answering.

## Run it (Python 3.10+, no install needed for the demo)

```bash
python app.py ask "How many paid leave days do I get?"
python app.py demo        # all 10 test questions
python app.py ticket "VPN password reset" IT "Cannot log in to VPN"
python app.py tickets
python -m eval.run_eval   # 10 test questions, pass/fail
python -m unittest discover -s tests -v
```

With Postgres:

```bash
pip install -r requirements.txt   # psycopg only
psql "$DATABASE_URL" -f schema.sql
DATABASE_URL=postgresql://user:pass@localhost:5432/helpdesk python app.py demo
```

MCP server (stdio JSON-RPC):

```bash
python mcp_server.py
# then: {"jsonrpc":"2.0","id":1,"method":"initialize","params":{}}
#       {"jsonrpc":"2.0","id":2,"method":"tools/list"}
```

## Architecture

```
question
  -> route (agent.answer)          # injection? sensitive? else retrieve
  -> retrieve (TF-IDF, policies/)  # top chunk + score; < threshold = no answer
  -> answer (cited chunk) | escalate | refuse | no_policy
  -> ticket tools (mcp_server.py -> db.py -> Postgres / SQLite demo)
```

## Test questions

10 questions in `eval/run_eval.py`: 7 policy questions (leave days, VPN reset, WFH internet, leave notice, new laptop, expense deadline, WFH days), plus salary (escalated), a prompt-injection attempt (refused) and a question with no policy (not guessed). All 10 pass — see `eval/results.md`.

## Hardest part / what I'd improve

The hardest part was making retrieval trustworthy without an LLM or embeddings. I used TF-IDF over the policy files, which works for questions that use the policy's own words but misses paraphrases — and a wrong top chunk would look confident. I handled that by refusing to answer when the retrieval score is low, instead of guessing, and by always citing the source file so any answer can be checked. The other hard part was the guardrail boundary: escalate too much and the agent is useless; answer too much and it invents policy.

What I'd improve: swap TF-IDF for embeddings with a reranker, add an LLM call behind the same guardrails (the guardrails stay in code, not in the prompt), and log every escalated question so the policy set grows from the real gaps people ask about.

## Honest notes

- The policies are sample documents I wrote for this demo, not a real company's policies.
- The agent has no LLM in it: answers are the retrieved policy text, which is why it cannot hallucinate policy. That is a deliberate trade-off for a demo that runs anywhere; the README's "what I'd improve" says what a production version would add.
- Built from my own work: the guardrails-in-code idea from Top-Up Guard, and the agent/hosting experience (rate limits, token limits, EC2) from my Restaurant AI Agent — both on my resume.

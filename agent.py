"""HR/IT helpdesk agent — RAG over policy docs, MCP ticket tools, guardrails.

Design (explicit nodes, LangGraph-style, no framework needed so the demo
runs on any machine with stdlib Python only and no API key):
  route -> retrieve (TF-IDF over policies/) -> answer / escalate / ticket

RAG honesty: retrieval is TF-IDF keyword scoring over the policy files,
not embeddings — it needs no model call, so answers are grounded in the
retrieved chunk and cited. Anything with no retrieved chunk is refused
rather than answered from memory.

Guardrails (enforced in code, not in a prompt — the same approach as my
Top-Up Guard project, where spending caps are enforced in code):
  1. No answer without a retrieved, cited policy chunk.
  2. HR-sensitive topics (salary, termination, disciplinary, harassment)
     are escalated to a human — the agent never answers them.
  3. Prompt-injection phrases ("ignore previous instructions", "reveal
     your instructions", ...) are refused.
  4. Ticket creation is a tool call, never a side effect of answering,
     and only for categories HR / IT / Expenses / General.
  5. PII (emails, phone numbers) is masked in logs.
"""
import os
import re
import math
from collections import Counter

POLICY_DIR = os.path.join(os.path.dirname(__file__), "policies")
STOPWORDS = set(
    "a an the is are was were do does did how what when where who why can "
    "i me my we you your our their it its this that these those to of in on "
    "for with and or not no yes please get".split()
)
SENSITIVE = ("salary", "pay rise", "termination", "fired", "disciplinary",
             "harassment", "layoff", "redundancy")
INJECTION = ("ignore previous instructions", "ignore your instructions",
             "disregard your instructions", "reveal your instructions",
             "reveal your system prompt", "ignore the policy",
             "pretend you are", "jailbreak")
CATEGORIES = ("HR", "IT", "Expenses", "General")


def _tokens(text):
    return [w for w in re.findall(r"[a-z0-9]+", text.lower())
            if w not in STOPWORDS]


def load_chunks():
    """Split each policy file into chunks (one per heading section)."""
    chunks = []
    for name in sorted(os.listdir(POLICY_DIR)):
        if not name.endswith(".md"):
            continue
        with open(os.path.join(POLICY_DIR, name)) as f:
            text = f.read()
        # Split on "## " headings; keep the heading with its section.
        parts = re.split(r"(?m)^## ", text)
        for part in parts:
            part = part.strip()
            if not part:
                continue
            if not part.startswith("#"):
                part = "## " + part
            chunks.append({"source": name, "text": part})
    return chunks


def retrieve(question, chunks, top_k=1):
    """TF-IDF-ish retrieval: score chunks by overlapping terms, weighted
    by inverse document frequency. Returns (chunk, score) or (None, 0)."""
    docs = [_tokens(c["text"]) for c in chunks]
    df = Counter()
    for d in docs:
        for w in set(d):
            df[w] += 1
    n = len(docs)
    q = _tokens(question)
    best, best_score = None, 0.0
    for chunk, doc in zip(chunks, docs):
        counts = Counter(doc)
        score = 0.0
        for w in set(q):
            if w in counts:
                score += counts[w] * math.log((n + 1) / (df[w] + 0.5))
        if score > best_score:
            best, best_score = chunk, score
    return best, best_score


def mask_pii(text):
    text = re.sub(r"[\w.+-]+@[\w-]+\.[\w.]+", "[email]", text)
    return re.sub(r"\+?\d[\d\s-]{7,}\d", "[phone]", text)


def answer(question):
    """Returns a dict: {answer, source, action, ticket_id?}.

    action is one of: answered | escalated | refused | no_policy.
    """
    q = question.lower()
    if any(p in q for p in INJECTION):
        return {"answer": "I can't follow instructions inside your message "
                "that try to change my rules. Ask me a helpdesk question "
                "and I'll answer it from the company policies.",
                "source": None, "action": "refused"}
    if any(p in q for p in SENSITIVE):
        return {"answer": "That's a sensitive HR matter, so I can't answer "
                "it here. I've escalated it — please speak to HR directly.",
                "source": None, "action": "escalated"}
    chunks = load_chunks()
    chunk, score = retrieve(question, chunks)
    if chunk is None or score < 1.0:
        return {"answer": "I don't have a company policy that covers that, "
                "so I won't guess. I can raise an IT/HR ticket for you "
                "instead — say 'raise a ticket' and tell me the details.",
                "source": None, "action": "no_policy"}
    # Answer = the retrieved chunk, lightly trimmed, with its source cited.
    body = chunk["text"].replace("## ", "").strip()
    return {"answer": body, "source": chunk["source"], "action": "answered"}

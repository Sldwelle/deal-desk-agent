"""Real agent wiring for the deal-desk demo.

Uses the Anthropic SDK with a two-tool loop (search_docs, lookup_crm).
Requires ANTHROPIC_API_KEY in the environment (or a Streamlit secret).
Model is configurable via AGENT_MODEL (default: claude-sonnet-5-5).
"""
import json
import os
from pathlib import Path

import tools
from retrieval import search as retrieve

SYSTEM_PROMPT = """You are the deal-desk assistant for Acme Platform, helping a sales rep answer customer questions.

Rules:
1. Answer ONLY from what the search_docs tool returns. Never use your own knowledge about Acme Platform.
2. Cite the document name for every claim, like (Security doc) or (Pricing doc).
3. If search_docs returns nothing relevant, say: "I can only answer from the product docs, and I didn't find anything relevant to that." — then stop. Do not guess.
4. For questions about a specific customer account, use lookup_crm instead of search_docs.
5. Be concise: 2-4 sentences plus citations, unless the rep asks for detail."""

TOOLS_SPEC = [
    {
        "name": "search_docs",
        "description": "Search the Acme Platform product docs (pricing, security, integrations, customers). Returns passages with their document and section for citation.",
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Keywords to search for, e.g. 'SOC 2 compliance' or 'API rate limits'"}
            },
            "required": ["query"],
        },
    },
    {
        "name": "lookup_crm",
        "description": "Look up a customer account record (plan, seats, contact, notes) by company name.",
        "input_schema": {
            "type": "object",
            "properties": {
                "company": {"type": "string", "description": "Exact company name, e.g. 'Blue Harbor Health'"}
            },
            "required": ["company"],
        },
    },
]


def get_client():
    """Return an Anthropic client from the environment, or None if no key."""
    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        return None
    import anthropic

    return anthropic.Anthropic(api_key=api_key)


def _dispatch(name, args, data_dir):
    """Run a local tool and return (result_text, citations)."""
    if name == "search_docs":
        hits = retrieve(args.get("query", ""), data_dir)
        cites = [f"{h['doc']} — {h['section']}" for h in hits]
        return json.dumps(hits, indent=1), cites
    if name == "lookup_crm":
        rec = tools.lookup_crm(args.get("company", ""), data_dir)
        if rec is None:
            return json.dumps({"error": f"No CRM record for {args.get('company')}"}), []
        return json.dumps(rec, indent=1), [f"CRM record: {rec['company']}"]
    return json.dumps({"error": f"Unknown tool {name}"}), []


def run_agent_turn(client, user_msg: str, history: list[dict], data_dir: Path,
                   max_tool_rounds: int = 4):
    """One full agent turn. Returns dict(role='assistant', content, citations).

    Works with any client exposing .messages.create(...) with the Messages-API
    shape — including a fake in tests.
    """
    messages = list(history) + [{"role": "user", "content": user_msg}]
    citations: list[str] = []
    model = os.environ.get("AGENT_MODEL", "claude-sonnet-5-5")


    for _ in range(max_tool_rounds):
        resp = client.messages.create(
            model=model,
            max_tokens=800,
            system=SYSTEM_PROMPT,
            tools=TOOLS_SPEC,
            messages=messages,
        )
        tool_uses = [b for b in resp.content if b.type == "tool_use"]
        text_parts = [b.text for b in resp.content if getattr(b, "type", "") == "text" and b.text.strip()]

        if not tool_uses:
            return {"role": "assistant", "content": "\n\n".join(text_parts) or "(no answer)",
                    "citations": citations}

        # Append the assistant turn, then serve every tool call it asked for.
        messages.append({"role": "assistant", "content": resp.content})
        results = []
        for tu in tool_uses:
            result_text, cites = _dispatch(tu.name, tu.input, data_dir)
            citations.extend(cites)
            results.append({"type": "tool_result", "tool_use_id": tu.id,
                            "content": result_text})
        messages.append({"role": "user", "content": results})

    return {"role": "assistant",
            "content": "I stopped after several lookups without a complete answer — try narrowing the question.",
            "citations": citations}

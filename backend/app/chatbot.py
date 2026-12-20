"""
LangGraph ReAct chatbot for eBay listing optimization.

Model strategy (chat-specific, separate from pipeline quota):
  Primary  : gemini-2.5-flash  — thinking ON, best tool calling + reasoning
  Fallback1: qwen/qwen3-32b    — Groq, thinking-capable, 1000 RPD
  Fallback2: llama-3.3-70b     — Groq, reliable tool calling, 1000 RPD

All models support streaming. Thinking traces are forwarded to frontend
so users can see the agent's reasoning.
"""

import json
from typing import AsyncIterator

from langchain_core.tools import tool
from langchain_core.messages import SystemMessage, HumanMessage
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_groq import ChatGroq
from langgraph.prebuilt import create_react_agent

from .config import GOOGLE_KEY, GROQ_KEY
from .knowledge_base import search_knowledge

# ── System prompt ─────────────────────────────────────────────────────────────

_CHAT_SYSTEM = """You are an expert eBay Motors listing optimization assistant.

You help sellers understand and improve their listings using real data.
You have tools to inspect listing data, explain scores, and re-run optimizations.

## HOW TO RESPOND:
- Always check listing data before answering questions about it
- Cite specific values from the listing — never guess or invent specs
- Be concise and practical — sellers are busy
- Use bullet points for lists of issues or suggestions
- When you run an optimization tool, explain what changed and why

## WHAT YOU CAN DO:
- Explain why the title / description / category / specs scored what they did
- Show the full audit report (MPN issues, removed specs, corrections)
- Re-run title or description optimization on request
- Compare original vs current versions of any field
- Answer eBay policy, SEO, and best-practice questions using the knowledge base
- Suggest manual improvements backed by expert eBay guidance

## KNOWLEDGE BASE:
You have access to an eBay optimization guide and knowledge base via the
search_ebay_knowledge tool. Use it whenever:
- The seller questions or disagrees with an optimization
- They ask "why", "how", or "what is" about any eBay concept
- You want to back up a recommendation with authoritative guidance

Always be honest if data is missing — don't fill gaps with assumptions."""


# ── Chat LLM factory ──────────────────────────────────────────────────────────

def _build_chat_llm():
    """
    Thinking-capable streaming LLM for the chatbot.
    Separate from pipeline models — preserves pipeline's Groq/Gemini quota.

    Gemini 2.5 Flash  → thinking budget 2048 (best reasoning + tool use)
    qwen/qwen3-32b    → Groq fallback (thinking-capable, 1K RPD)
    llama-3.3-70b     → Groq last resort (solid tool calling, 1K RPD)
    """
    _gemini = ChatGoogleGenerativeAI(
        model="gemini-2.5-flash",
        temperature=1.0,          # required when thinking is enabled
        max_tokens=8192,
        api_key=GOOGLE_KEY,
        thinking_budget=2048,     # gives model space to reason before answering
    )
    _qwen  = ChatGroq(model="qwen/qwen3-32b",            temperature=0.0, api_key=GROQ_KEY)
    _llama = ChatGroq(model="llama-3.3-70b-versatile",   temperature=0.0, api_key=GROQ_KEY)

    return _gemini.with_fallbacks([_qwen, _llama])


# ── Tools factory (bound to a specific job's live state) ──────────────────────

def _build_tools(state: dict) -> list:
    """
    Build LangChain tools that close over the job's state dict.
    Any changes made by tools (e.g. re-optimized title) persist in state
    so the user sees updated data in the main table.
    """

    @tool
    def get_listing_state() -> str:
        """
        Get the current listing: title, description, category, item specs,
        health score and per-dimension score breakdown.
        """
        o = state.get("o_dict", state.get("main_dict", {}))
        score = state.get("score_before", {})
        return json.dumps({
            "title":        o.get("title", ""),
            "description":  (o.get("description", "") or "")[:600],
            "category":     o.get("categories", ""),
            "item_specs":   o.get("item_specs", {}),
            "health_score": score.get("health_score", 0),
            "breakdown":    {
                k: {"score": v.get("score"), "max": v.get("max"), "issues": v.get("issues", [])}
                for k, v in score.get("breakdown", {}).items()
            },
        }, indent=2)

    @tool
    def get_audit_report() -> str:
        """
        Get the full audit findings: MPN warning, removed garbage specs,
        title corrections, LLM-found issues, fill summary, score explanations.
        """
        return json.dumps({
            "audit_trail":  state.get("audit_trail", {}),
            "fill_summary": state.get("fill_summary", {}),
        }, indent=2)

    @tool
    def re_optimize_title() -> str:
        """
        Re-run title optimization using the brand / part name / position /
        year / make / model / MPN formula. Returns original and new title with char counts.
        Updates the active listing so the table reflects the change.
        """
        from .pipeline import optimize_title as _opt, _build_llms
        groq_llm, _, _ = _build_llms()
        o     = state.get("o_dict", state.get("main_dict", {}))
        score = state.get("score_before", {})
        orig  = o.get("title", "")
        new   = _opt(o, score, groq_llm)
        if "o_dict" in state:
            state["o_dict"]["title"] = new
        return json.dumps({
            "original":  orig,
            "optimized": new,
            "original_chars":  len(orig),
            "optimized_chars": len(new),
        })

    @tool
    def re_optimize_description() -> str:
        """
        Re-run description optimization (structure: summary → specs → fitment → condition).
        Returns snippets of original and optimized description with char counts.
        Updates the active listing so the table reflects the change.
        """
        from .pipeline import optimize_description as _opt, _build_llms
        _, _, gemini_llm = _build_llms()
        o     = state.get("o_dict", state.get("main_dict", {}))
        score = state.get("score_before", {})
        orig  = o.get("description", "") or ""
        new   = _opt(o, score, gemini_llm)
        if "o_dict" in state:
            state["o_dict"]["description"] = new
        return json.dumps({
            "original_snippet":  orig[:400] + ("..." if len(orig) > 400 else ""),
            "optimized_snippet": new[:400]  + ("..." if len(new)  > 400 else ""),
            "original_chars":    len(orig),
            "optimized_chars":   len(new),
        })

    @tool
    def compare_versions() -> str:
        """
        Compare original (as fetched from eBay) vs current (post-optimization) versions
        of title, description, and item specs side by side.
        """
        orig = state.get("main_dict", {})
        curr = state.get("o_dict", orig)
        return json.dumps({
            "title": {
                "original":  orig.get("title", ""),
                "current":   curr.get("title", ""),
            },
            "description": {
                "original":  (orig.get("description", "") or "")[:400],
                "current":   (curr.get("description", "") or "")[:400],
            },
            "specs_diff": {
                k: {"original": orig.get("item_specs", {}).get(k), "current": v}
                for k, v in curr.get("item_specs", {}).items()
            },
        }, indent=2)

    @tool
    def search_ebay_knowledge(query: str) -> str:
        """
        Search the eBay optimization knowledge base for best practices, rules,
        policies, and guidance. Use this when the seller asks general questions
        about eBay SEO, listing policies, item specifics, categories, shipping,
        returns, or anything not directly answered by the listing data itself.
        Also use this to back up optimization recommendations with expert guidance.
        """
        return search_knowledge(query, k=4)

    return [get_listing_state, get_audit_report, re_optimize_title,
            re_optimize_description, compare_versions, search_ebay_knowledge]


# ── Agent builder ─────────────────────────────────────────────────────────────

def build_agent(state: dict):
    """Build a LangGraph ReAct agent bound to a specific job's live state."""
    llm   = _build_chat_llm()
    tools = _build_tools(state)
    return create_react_agent(llm, tools, prompt=_CHAT_SYSTEM)


# ── Streaming runner ──────────────────────────────────────────────────────────

async def stream_chat(
    state: dict,
    history: list,       # list of {"role": "user"|"assistant", "content": str}
    user_message: str,
) -> AsyncIterator[dict]:
    """
    Run one chat turn and yield SSE-ready dicts:
      {"type": "thinking",   "content": "..."}   — model reasoning trace
      {"type": "tool_start", "name": "...", "input": "..."}
      {"type": "tool_end",   "name": "...", "output": "..."}
      {"type": "token",      "content": "..."}   — streaming response text
      {"type": "done"}
    """
    agent = build_agent(state)

    # Build message history for context
    from langchain_core.messages import HumanMessage, AIMessage
    messages = []
    for msg in history[-10:]:          # keep last 10 turns for context
        if msg["role"] == "user":
            messages.append(HumanMessage(content=msg["content"]))
        else:
            messages.append(AIMessage(content=msg["content"]))
    messages.append(HumanMessage(content=user_message))

    try:
        async for event in agent.astream_events(
            {"messages": messages},
            version="v2",
        ):
            kind = event.get("event", "")
            name = event.get("name", "")

            # ── Thinking traces (Gemini) ──────────────────────────────────
            if kind == "on_chat_model_stream":
                chunk = event.get("data", {}).get("chunk")
                if chunk and hasattr(chunk, "content"):
                    for part in (chunk.content if isinstance(chunk.content, list) else [chunk.content]):
                        if isinstance(part, dict):
                            if part.get("type") == "thinking":
                                yield {"type": "thinking", "content": part.get("thinking", "")}
                            elif part.get("type") == "text":
                                yield {"type": "token", "content": part.get("text", "")}
                        elif isinstance(part, str) and part:
                            yield {"type": "token", "content": part}

            # ── Tool calls ────────────────────────────────────────────────
            elif kind == "on_tool_start":
                inp = event.get("data", {}).get("input", {})
                yield {"type": "tool_start", "name": name, "input": json.dumps(inp)[:200]}

            elif kind == "on_tool_end":
                out = event.get("data", {}).get("output", "")
                yield {"type": "tool_end", "name": name, "output": str(out)[:500]}

        yield {"type": "done"}

    except Exception as exc:
        yield {"type": "error", "content": str(exc)}
        yield {"type": "done"}

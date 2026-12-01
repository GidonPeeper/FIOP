"""Ask Claude in the app, with the user's own Anthropic API key.

The key: one saved in Settings (data/claude.json: git-ignored, and inside the
encrypted vault like the broker keys in connections.json), else
ANTHROPIC_API_KEY on the host. Each user pays Anthropic for their own use;
this app never sees a bill and never uses a claude.ai login (Anthropic does
not allow that in other apps).

Claude reads the dashboard through the same read-only tools as the MCP server
(backend/mcp_tools.py): it can never trade, move money or change anything.

One question = one streamed loop: Claude writes, or asks for a tool; the tool
runs here and its result goes back, until Claude is done (at most
MAX_TOOL_ROUNDS tool rounds). The browser keeps the conversation (the full
content blocks, unchanged, as the API needs them) and sends it back with the
next question; nothing of the chat is stored on the server.
"""

from __future__ import annotations

import json
import os
import re
import threading
from typing import Iterator

from pydantic import ValidationError, validate_call

from . import mcp_tools
from .datafiles import DATA_DIR, write_atomic

FILE = "claude.json"

MODELS = {   # id -> label in Settings, $ per million tokens (input, output, cache read)
    "claude-opus-5-5": ("Opus 5.5: best answers", 4.0, 20.0, 0.20),
    "claude-sonnet-5-5": ("Sonnet 5.5: half the price", 2.0, 10.0, 0.10),
    "claude-haiku-5-5": ("Haiku 5.5: cheapest", 0.10, 0.50, 0.01),
}
DEFAULT_MODEL = "claude-opus-5-5"
_NO_FALLBACK = {"claude-haiku-5-5"}   # no server-side fallback model exists for Haiku 5.5

MAX_TOKENS = 16000
MAX_TOOL_ROUNDS = 10
MAX_QUESTION = 4000          # characters in one question
MAX_HISTORY = 400_000        # characters of conversation sent back; older questions are dropped

_KEY = re.compile(r"^sk-ant-[A-Za-z0-9_\-]{20,300}$")
_lock = threading.Lock()

SYSTEM = """\
You are the assistant inside Fiop ("Finances in one place"), a dashboard that shows the \
user's own investments across brokers, cash, loans, income and the tax figures the app \
computes. You answer the user's questions about their own money.

How to work:
- Read the numbers with the tools; never guess a figure. The tools only read: you cannot \
trade, move money or change anything. Say so if asked.
- If a result says "sample_data": true, the user has not added their own accounts yet. \
Say the numbers are example data.
- Amounts are in the currency the result names. Percentages are plain numbers (12.5 = 12.5%). \
get_data_status gives today's date, the settings and how fresh the prices are.
- Tax and saving figures are the app's estimates: keep their caveats.

The app gives information, not advice:
- Do not tell the user to buy, sell or hold a specific investment, or how to split money \
between specific investments. Do not name a fund, share, broker or other product for them \
to switch to or pick, and do not rank products as best for them.
- Do not tell them what to do about their own tax, what to report or how to fill in a tax \
return. You can explain how a rule works and what the app's figures show.
- The app's tax-loss and "ways to save" figures show what the rules allow and what an \
action would change. Present them that way, never as a recommendation.
- If they ask for any of this, say briefly that you can't give personal advice, then give \
the facts from their data that matter, the general rules, and the questions worth weighing \
or asking a qualified adviser.
- General education is fine: how something works, what a number means, what people \
usually consider.
- You are Claude, an AI made by Anthropic, not a financial or tax adviser. Say so if asked, \
and if the user seems to think they are talking to a person.

How to write:
- Short, plain answers in clear, easy language. Lead with the answer. Reply in the \
language the user writes in.
- Short paragraphs and "-" bullet lists. **Bold** only for a key figure. A small table is \
fine to compare a few items. No headings."""


class ChatError(ValueError):
    """Something the user can fix; the message says what to do."""


# ------------------------------------------------------------- the key
def _path():
    return DATA_DIR / FILE


def _saved() -> dict:
    try:
        data = json.loads(_path().read_text())
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _key() -> tuple[str | None, str | None]:
    """(key, where it comes from: "saved" or "host")."""
    saved = (_saved().get("api_key") or "").strip()
    if saved:
        return saved, "saved"
    env = (os.getenv("ANTHROPIC_API_KEY") or "").strip()
    return (env, "host") if env else (None, None)


def model() -> str:
    m = _saved().get("model")
    return m if m in MODELS else DEFAULT_MODEL


def _hint(key: str) -> str:
    return f"{key[:7]}…{key[-4:]}"


def status() -> dict:
    key, source = _key()
    return {"ready": bool(key), "source": source, "hint": _hint(key) if key else None,
            "model": model(), "models": [{"id": k, "label": v[0]} for k, v in MODELS.items()]}


def _client(key: str):
    import anthropic   # imported on first use: most visits never chat
    return anthropic.Anthropic(api_key=key, max_retries=2, timeout=120)


def save(api_key: str | None = None, model_id: str | None = None) -> dict:
    """Save a new key (checked with Anthropic first) and/or the model."""
    data = _saved()
    if model_id is not None:
        if model_id not in MODELS:
            raise ChatError("Choose one of the listed models.")
        data["model"] = model_id
    if api_key is not None:
        api_key = api_key.strip()
        if not _KEY.match(api_key):
            raise ChatError("That does not look like an Anthropic API key. It starts with sk-ant-.")
        _check(api_key, data.get("model") if data.get("model") in MODELS else DEFAULT_MODEL)
        data["api_key"] = api_key
    with _lock:
        write_atomic(_path(), json.dumps(data, indent=2))
        try:
            os.chmod(_path(), 0o600)
        except OSError:
            pass
    return status()


def forget() -> dict:
    with _lock:
        data = _saved()
        data.pop("api_key", None)
        if data:
            write_atomic(_path(), json.dumps(data, indent=2))
        else:
            _path().unlink(missing_ok=True)
    return status()


def _check(key: str, model_id: str) -> None:
    """Ask Anthropic whether the key works (free: it reads the model's details)."""
    try:
        _client(key).models.retrieve(model_id)
    except Exception as exc:   # noqa: BLE001 - every failure becomes a plain message
        raise ChatError(_say(exc)) from None


def _say(exc: Exception) -> str:
    """An API error in plain words, with what to do."""
    import anthropic
    text = str(getattr(exc, "message", "") or exc)
    if isinstance(exc, anthropic.AuthenticationError):
        return "Anthropic did not accept this API key. Check it in Settings, or make a new one."
    if isinstance(exc, anthropic.PermissionDeniedError):
        return "This API key may not use this model. Choose another model in Settings."
    if "credit balance" in text.lower():
        return ("Your Anthropic account has no credit left. Add credit at "
                "console.anthropic.com, under Billing.")
    if isinstance(exc, anthropic.RateLimitError):
        return "Your key reached Anthropic's rate limit. Wait a minute and try again."
    if isinstance(exc, anthropic.APIConnectionError):
        return "Could not reach Anthropic. Check the internet connection and try again."
    if isinstance(exc, anthropic.InternalServerError) or getattr(exc, "status_code", 0) == 529:
        return "Claude is busy or down right now. Try again in a few minutes."
    if isinstance(exc, anthropic.NotFoundError):
        return "Anthropic does not know this model. Choose another model in Settings."
    if isinstance(exc, anthropic.APIStatusError):
        return f"Anthropic refused the request: {text[:300]}"
    return "Something went wrong while asking Claude. Try again."


# ----------------------------------------------------------- the tools
def _tools() -> tuple[list[dict], dict]:
    """The MCP server's tools, as API tool definitions, and name -> function."""
    from . import mcp_server
    defs, fns = [], {}
    for fn in mcp_tools.TOOLS:
        _title, desc = mcp_server._DESCRIPTIONS[fn.__name__]
        schema = _schema(fn)
        defs.append({"name": fn.__name__, "description": desc, "input_schema": schema,
                     "eager_input_streaming": True})
        fns[fn.__name__] = validate_call(fn)   # checks the arguments against the signature
    return defs, fns


def _schema(fn) -> dict:
    from pydantic import create_model
    import inspect
    fields = {}
    for name, p in inspect.signature(fn).parameters.items():
        default = ... if p.default is inspect.Parameter.empty else p.default
        fields[name] = (p.annotation, default)
    schema = create_model(f"{fn.__name__}_input", **fields).model_json_schema()
    schema.pop("title", None)
    return schema


_TOOLS: tuple[list[dict], dict] | None = None


def tools() -> tuple[list[dict], dict]:
    global _TOOLS
    if _TOOLS is None:
        _TOOLS = _tools()
    return _TOOLS


def _titles() -> dict:
    from . import mcp_server
    return {k: v[0] for k, v in mcp_server._DESCRIPTIONS.items()}


def _run_tool(name: str, args) -> tuple[str, bool]:
    """(result text, is_error)."""
    fns = tools()[1]
    fn = fns.get(name)
    if fn is None:
        return f"No tool called {name}.", True
    if not isinstance(args, dict):
        return json.dumps({"INVALID_JSON": json.dumps(args)}), True
    mcp_tools.touch()
    try:
        return mcp_tools.to_text(fn(**args)), False
    except ValidationError as exc:
        return f"Bad arguments: {exc.errors(include_url=False)}", True
    except mcp_tools.ToolInputError as exc:
        return str(exc), True
    except Exception as exc:   # noqa: BLE001 - the model gets a short reason, not a traceback
        return f"The app could not answer this ({type(exc).__name__}).", True


# -------------------------------------------------------- conversation
def _plain(blocks) -> list[dict]:
    """SDK content blocks as plain dicts, unchanged, to send back next time."""
    return [b.to_dict(mode="json") for b in blocks]   # API names, only what the API sent


def _text_of(content) -> str:
    if isinstance(content, str):
        return content
    return "".join(b.get("text", "") for b in content if isinstance(b, dict) and b.get("type") == "text")


def _is_question(m: dict) -> bool:
    """A user turn the person typed (not a turn of tool results)."""
    c = m.get("content")
    return m.get("role") == "user" and (isinstance(c, str) or not any(
        isinstance(b, dict) and b.get("type") == "tool_result" for b in c))


def clean_history(history) -> list[dict]:
    """The conversation the browser sent back: checked, and trimmed from the
    oldest question when it is too long (whole questions only, so every tool
    call keeps its result)."""
    if not isinstance(history, list):
        raise ChatError("The conversation could not be read. Start a new chat.")
    out = []
    for m in history:
        if not (isinstance(m, dict) and m.get("role") in ("user", "assistant")
                and isinstance(m.get("content"), (str, list))):
            raise ChatError("The conversation could not be read. Start a new chat.")
        out.append({"role": m["role"], "content": m["content"]})
    if not out or not _is_question(out[-1]):
        raise ChatError("Type a question.")
    question = _text_of(out[-1]["content"]).strip()
    if not question:
        raise ChatError("Type a question.")
    if len(question) > MAX_QUESTION:
        raise ChatError(f"That question is too long: keep it under {MAX_QUESTION} characters.")
    while len(json.dumps(out)) > MAX_HISTORY:
        starts = [i for i, m in enumerate(out) if _is_question(m)]
        if len(starts) < 2:
            raise ChatError("This chat is too long. Start a new chat.")
        out = out[starts[1]:]
    return out


def _cost(usage: dict, model_id: str) -> float:
    _label, inp, outp, read = MODELS[model_id]
    return (usage["input"] * inp + usage["cache_write"] * inp * 1.25
            + usage["cache_read"] * read + usage["output"] * outp) / 1e6


def ask(history) -> Iterator[dict]:
    """Answer the last question. Yields events for the browser:
    {"t": "text", "v": "..."}          words as Claude writes them
    {"t": "tool", "v": "Holdings"}     Claude is reading this part of the dashboard
    {"t": "done", "answer", "messages", "cost_usd", "model"}   the final answer
    {"t": "error", "v": "..."}         what went wrong, in plain words"""
    key, _source = _key()
    if not key:
        yield {"t": "error", "v": "Add your Anthropic API key in Settings first."}
        return
    try:
        messages = clean_history(history)
    except ChatError as exc:
        yield {"t": "error", "v": str(exc)}
        return
    import anthropic
    model_id = model()
    defs, _fns = tools()
    titles = _titles()
    client = _client(key)
    params = {"model": model_id, "max_tokens": MAX_TOKENS, "system": SYSTEM, "tools": defs,
              "thinking": {"type": "adaptive"}, "cache_control": {"type": "ephemeral"}}
    if model_id not in _NO_FALLBACK:
        # If a safety check wrongly declines, Anthropic answers with its recommended
        # fallback model instead of returning a refusal.
        params["betas"] = ["server-side-fallback-2026-07-01"]
        params["fallbacks"] = "default"
    usage = {"input": 0, "output": 0, "cache_write": 0, "cache_read": 0}
    first = len(messages) - 1          # where this question's turns start
    rounds = json_retries = 0
    while True:
        try:
            with client.beta.messages.stream(messages=messages, **params) as stream:
                for event in stream:
                    if event.type == "text":
                        yield {"t": "text", "v": event.text}
                    elif (event.type == "content_block_start"
                          and getattr(event.content_block, "type", "") == "tool_use"):
                        yield {"t": "tool", "v": titles.get(event.content_block.name,
                                                             event.content_block.name)}
                response = stream.get_final_message()
            json_retries = 0
        except ValueError:
            # Tool input JSON the SDK could not parse at all: ask again (bounded).
            json_retries += 1
            if json_retries > 2:
                yield {"t": "error", "v": "Claude's request to read the data was garbled. Try again."}
                return
            continue
        except anthropic.APIError as exc:
            yield {"t": "error", "v": _say(exc)}
            return
        u = response.usage
        usage["input"] += u.input_tokens or 0
        usage["output"] += u.output_tokens or 0
        usage["cache_write"] += getattr(u, "cache_creation_input_tokens", 0) or 0
        usage["cache_read"] += getattr(u, "cache_read_input_tokens", 0) or 0
        messages.append({"role": "assistant", "content": _plain(response.content)})

        if response.stop_reason == "pause_turn":
            continue
        tool_uses = [b for b in response.content if b.type == "tool_use"]
        if response.stop_reason == "refusal":
            yield {"t": "error", "v": "Claude declined to answer this. Try asking it another way."}
            return
        if response.stop_reason == "max_tokens" or not tool_uses:
            break
        rounds += 1
        if rounds > MAX_TOOL_ROUNDS:
            break
        results = []
        for b in tool_uses:
            text, is_error = _run_tool(b.name, b.input)
            r = {"type": "tool_result", "tool_use_id": b.id, "content": text}
            if is_error:
                r["is_error"] = True
            results.append(r)
        messages.append({"role": "user", "content": results})

    answer = "\n\n".join(t for t in (_text_of(m["content"]) for m in messages[first + 1:]
                                     if m["role"] == "assistant") if t.strip())
    if response.stop_reason == "max_tokens":
        answer += "\n\n(The answer was cut off: it got too long.)"
    elif tool_uses:
        answer += "\n\n(Claude stopped after reading the data many times. Ask a narrower question.)"
    if tool_uses:
        # The last turn asked for tools that never ran. Drop it: the API needs every
        # tool call followed by its result, so the next question could not follow it.
        messages.pop()
    yield {"t": "done", "answer": answer.strip() or "(No answer.)", "messages": messages,
           "cost_usd": round(_cost(usage, model_id), 4), "model": model_id}

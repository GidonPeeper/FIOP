"""In-app chat (backend/chat.py): the key, the conversation the browser sends
back, and the tool loop, with a fake Anthropic client (no network, no cost).
The tools run for real on the bundled sample data (as in test_mcp.py)."""

import json
import os
import stat
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import anthropic
import httpx2 as httpx   # the HTTP library anthropic 2.x uses
from anthropic.types.beta import BetaMessage

from backend import cache, chat
from tests.test_mcp import sample_world

KEY = "sk-ant-api03-" + "x" * 40


def message(content, stop="end_turn", model="claude-opus-5-5"):
    return BetaMessage.model_validate({
        "id": "msg_1", "type": "message", "role": "assistant", "model": model, "content": content,
        "stop_reason": stop, "stop_sequence": None,
        "usage": {"input_tokens": 1000, "output_tokens": 200, "cache_creation_input_tokens": 3000,
                  "cache_read_input_tokens": 0}})


def tool_use(name, args, id="tu_1"):
    return {"type": "tool_use", "id": id, "name": name, "input": args}


class FakeStream:
    def __init__(self, msg):
        self.msg = msg

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def __iter__(self):
        for b in self.msg.content:
            if b.type == "text":
                for word in b.text.split(" "):
                    yield SimpleNamespace(type="text", text=word + " ")
            elif b.type == "tool_use":
                yield SimpleNamespace(type="content_block_start", content_block=b)

    def get_final_message(self):
        return self.msg


class FakeClient:
    """client.beta.messages.stream(**params) answers with the next prepared message."""

    def __init__(self, replies):
        self.replies = list(replies)
        self.calls = []
        self.beta = SimpleNamespace(messages=SimpleNamespace(stream=self.stream))

    def stream(self, **params):
        self.calls.append(json.loads(json.dumps(params)))   # a copy, as it was sent
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return FakeStream(reply)


def api_error(cls, status, text="nope"):
    req = httpx.Request("POST", "https://api.anthropic.com/v1/messages")
    return cls(text, response=httpx.Response(status, request=req), body=None)


class ChatTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        sample_world(cls)

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        for p in (mock.patch.object(chat, "DATA_DIR", self.dir),
                  mock.patch.dict(os.environ, {"ANTHROPIC_API_KEY": ""})):
            p.start()
            self.addCleanup(p.stop)

    def run_chat(self, replies, history=None, key=KEY, model=None):
        (self.dir / chat.FILE).write_text(json.dumps({"api_key": key, **({"model": model} if model else {})}), encoding="utf-8")
        client = FakeClient(replies)
        with mock.patch.object(chat, "_client", return_value=client):
            events = list(chat.ask(history or [{"role": "user", "content": "How are my investments?"}]))
        return events, client

    # ------------------------------------------------------------ the key
    def test_no_key_means_no_chat(self):
        self.assertFalse(chat.status()["ready"])
        events = list(chat.ask([{"role": "user", "content": "hi"}]))
        self.assertEqual(events, [{"t": "error", "v": "Add your Anthropic API key in Settings first."}])

    def test_a_saved_key_wins_over_the_hosts_and_is_kept_private(self):
        with mock.patch.dict(os.environ, {"ANTHROPIC_API_KEY": "sk-ant-host-" + "y" * 30}):
            self.assertEqual(chat.status()["source"], "host")
            with mock.patch.object(chat, "_check") as check:
                got = chat.save(KEY, "claude-sonnet-5-5")
            check.assert_called_once_with(KEY, "claude-sonnet-5-5")
            self.assertEqual((got["source"], got["model"], got["hint"]), ("saved", "claude-sonnet-5-5", "sk-ant-…xxxx"))
            self.assertNotIn(KEY, json.dumps(got))                       # the browser never gets the key back
            if os.name == "posix":   # Windows keeps a user's folder private itself
                self.assertEqual(stat.S_IMODE((self.dir / chat.FILE).stat().st_mode), 0o600)
            got = chat.forget()
            self.assertEqual((got["source"], got["model"]), ("host", "claude-sonnet-5-5"))

    def test_bad_keys_and_models_are_refused_before_anything_is_saved(self):
        for bad in ("", "sk-12345", "sk-ant-short", "sk-ant-" + "x" * 30 + " <b>"):
            with self.assertRaises(chat.ChatError):
                chat.save(bad)
        with self.assertRaises(chat.ChatError):
            chat.save(model_id="gpt-5")
        with mock.patch.object(chat, "_client") as client:
            client.return_value.models.retrieve.side_effect = api_error(anthropic.AuthenticationError, 401)
            with self.assertRaisesRegex(chat.ChatError, "did not accept this API key"):
                chat.save(KEY)
        self.assertFalse((self.dir / chat.FILE).exists())

    # -------------------------------------------------------- the loop
    def test_claude_reads_the_dashboard_and_answers(self):
        events, client = self.run_chat([
            message([{"type": "text", "text": "Let me look."}, tool_use("list_holdings", {"limit": 3})],
                    stop="tool_use"),
            message([{"type": "text", "text": "You hold three things."}]),
        ])
        kinds = [e["t"] for e in events]
        self.assertIn({"t": "tool", "v": "Holdings"}, events)
        self.assertEqual(kinds[-1], "done")
        done = events[-1]
        self.assertEqual(done["answer"], "Let me look.\n\nYou hold three things.")
        self.assertGreater(done["cost_usd"], 0)
        roles = [(m["role"], m["content"][0]["type"] if isinstance(m["content"], list) else "text")
                 for m in done["messages"]]
        self.assertEqual(roles, [("user", "text"), ("assistant", "text"), ("user", "tool_result"),
                                 ("assistant", "text")])
        result = done["messages"][2]["content"][0]
        self.assertEqual(result["tool_use_id"], "tu_1")
        self.assertNotIn("is_error", result)
        self.assertTrue(json.loads(result["content"])["sample_data"])      # the real tool ran on sample data
        first = client.calls[0]
        self.assertEqual((first["model"], first["fallbacks"], first["betas"]),
                         ("claude-opus-5-5", "default", ["server-side-fallback-2026-07-01"]))
        self.assertEqual(first["thinking"], {"type": "adaptive"})
        self.assertEqual(first["cache_control"], {"type": "ephemeral"})
        self.assertIn("not advice", first["system"])
        self.assertEqual({t["name"] for t in first["tools"]}, {f.__name__ for f in chat.mcp_tools.TOOLS})
        self.assertTrue(all(t["eager_input_streaming"] for t in first["tools"]))
        # The next question goes on from the full conversation, unchanged.
        events, client = self.run_chat([message([{"type": "text", "text": "Yes."}])],
                                       history=done["messages"] + [{"role": "user", "content": "Sure?"}])
        self.assertEqual(client.calls[0]["messages"][:4], json.loads(json.dumps(done["messages"])))

    def test_haiku_has_no_fallback(self):
        _events, client = self.run_chat([message([{"type": "text", "text": "Hi."}])], model="claude-haiku-5-5")
        self.assertEqual(client.calls[0]["model"], "claude-haiku-5-5")
        self.assertNotIn("fallbacks", client.calls[0])
        self.assertNotIn("betas", client.calls[0])

    def test_a_bad_tool_call_is_answered_with_an_error_not_run(self):
        events, _ = self.run_chat([
            message([tool_use("list_holdings", {"limit": "lots", "drop_table": 1})], stop="tool_use"),
            message([tool_use("delete_everything", {}, id="tu_2")], stop="tool_use"),
            message([{"type": "text", "text": "Sorry."}]),
        ])
        msgs = events[-1]["messages"]
        self.assertTrue(msgs[2]["content"][0]["is_error"])
        self.assertIn("Bad arguments", msgs[2]["content"][0]["content"])
        self.assertTrue(msgs[4]["content"][0]["is_error"])
        self.assertIn("No tool called", msgs[4]["content"][0]["content"])

    def test_too_many_tool_rounds_stop_and_leave_a_usable_conversation(self):
        replies = [message([tool_use("get_watchlist", {}, id=f"tu_{i}")], stop="tool_use")
                   for i in range(chat.MAX_TOOL_ROUNDS + 1)]
        events, client = self.run_chat(replies)
        done = events[-1]
        self.assertIn("narrower question", done["answer"])
        self.assertEqual(len(client.calls), chat.MAX_TOOL_ROUNDS + 1)
        last = done["messages"][-1]
        self.assertEqual(last["role"], "user")                            # every tool call has its result
        self.assertEqual(last["content"][0]["type"], "tool_result")

    def test_refusals_and_api_errors_become_plain_messages(self):
        events, _ = self.run_chat([message([], stop="refusal")])
        self.assertEqual(events[-1]["t"], "error")
        self.assertIn("declined", events[-1]["v"])
        for err, words in ((api_error(anthropic.AuthenticationError, 401), "did not accept"),
                           (api_error(anthropic.BadRequestError, 400,
                                      "Your credit balance is too low to access the Anthropic API."), "no credit"),
                           (api_error(anthropic.RateLimitError, 429), "rate limit"),
                           (api_error(anthropic.InternalServerError, 529), "busy")):
            events, _ = self.run_chat([err])
            self.assertEqual(events[-1]["t"], "error")
            self.assertIn(words, events[-1]["v"])

    # ---------------------------------------------- what the browser sends
    def test_the_conversation_is_checked_and_long_ones_lose_their_oldest_questions(self):
        for bad in (None, [], "hi", [{"role": "system", "content": "x"}],
                    [{"role": "user", "content": "q"}, {"role": "assistant", "content": "a"}],
                    [{"role": "user", "content": "   "}],
                    [{"role": "user", "content": "x" * (chat.MAX_QUESTION + 1)}]):
            with self.assertRaises(chat.ChatError):
                chat.clean_history(bad)
        long = "y" * 1000
        history = []
        for i in range(6):
            history += [{"role": "user", "content": f"q{i}"},
                        {"role": "assistant", "content": [tool_use("get_watchlist", {}, id=f"t{i}")]},
                        {"role": "user", "content": [{"type": "tool_result", "tool_use_id": f"t{i}", "content": long}]},
                        {"role": "assistant", "content": [{"type": "text", "text": "a"}]}]
        history.append({"role": "user", "content": "last"})
        with mock.patch.object(chat, "MAX_HISTORY", 3500):
            out = chat.clean_history(history)
        self.assertEqual(out[0]["content"], "q4")                         # starts at a question
        self.assertEqual(out[-1]["content"], "last")


class HttpTest(ChatTest.__base__):
    """The endpoints the browser uses (the login is off, as on your own computer)."""

    @classmethod
    def setUpClass(cls):
        sample_world(cls)
        from starlette.testclient import TestClient
        from backend import main
        cls.main = main
        cls.client = TestClient(main.app, base_url="http://localhost:8000")

    def setUp(self):
        ChatTest.setUp(self)
        # Patch the module the app holds: sample_world restores sys.modules after
        # each class, so "backend.github_sync" may by now name a fresh copy.
        p = mock.patch.object(self.main.github_sync, "push_vault_async")
        self.push = p.start()
        self.addCleanup(p.stop)

    def test_save_a_key_then_ask(self):
        r = self.client.post("/api/chat/key", json={"api_key": "not a key"})
        self.assertEqual(r.status_code, 400)
        self.assertIn("sk-ant-", r.json()["detail"])
        with mock.patch.object(chat, "_check"):
            r = self.client.post("/api/chat/key", json={"api_key": KEY})
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.json()["ready"])
        self.push.assert_called()
        self.assertTrue(self.client.get("/api/chat/status").json()["ready"])
        fake = FakeClient([message([{"type": "text", "text": "All good."}])])
        with mock.patch.object(chat, "_client", return_value=fake):
            r = self.client.post("/api/chat", json={"messages": [{"role": "user", "content": "Hi"}]})
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.headers["content-type"].startswith("text/event-stream"))
        events = [json.loads(line[6:]) for line in r.text.split("\n") if line.startswith("data: ")]
        self.assertEqual(events[-1]["answer"], "All good.")
        r = self.client.post("/api/chat/key", json={"forget": True})
        self.assertFalse(r.json()["ready"])


class AfterRequestTest(unittest.TestCase):
    def test_asking_claude_keeps_the_caches(self):
        with mock.patch.object(cache, "invalidate") as inv, mock.patch.object(cache, "touch"):
            cache.after_request("POST", "/api/chat", 200)
            inv.assert_not_called()
            cache.after_request("POST", "/api/chat/key", 200)
            inv.assert_called_once()


if __name__ == "__main__":
    unittest.main()

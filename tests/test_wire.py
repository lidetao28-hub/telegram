"""A real multiplex daemon, plugin discovery and PTB; only the HTTP peers are fixtures."""

import asyncio
import json
import os
import sys
from pathlib import Path
from queue import Empty, Queue
import subprocess
import zipfile

import pytest
import sqlite3
import threading
import time
from urllib.parse import parse_qs
from http.server import ThreadingHTTPServer
from tests.gateway.fixtures.local_recovery_probe import Model, daemon, child_env
from tests.waiting import wait_until

BOT = dict(id=42, is_bot=True, first_name="QA", username="QaBot")
HUMAN = dict(id=4, is_bot=False, first_name="Test")
CHAT = dict(id=-1007001, type="supergroup", title="Test", is_forum=True)
NAME = "telegram-task-router"


def update(mid, tag, parent=None, actor=HUMAN, mention=True):
    msg = {
        "chat": CHAT,
        "from": actor,
        "date": int(time.time()),
        "message_id": mid,
        "text": ("😀 @QaBot " if mention else "") + tag,
    }
    if CHAT["is_forum"]:
        msg.update(message_thread_id=75, is_topic_message=True)
    elif parent:
        msg["message_thread_id"] = parent["message_id"]
    if mention:
        msg["entities"] = [dict(type="mention", offset=3, length=6)]
    if parent:
        msg["reply_to_message"] = parent
    return {"update_id": 10000 + mid, "message": msg}


class LocalPeer(Model):
    def do_GET(self):
        if not self.path.startswith("/proof/"):
            return self.send_error(404)
        self.server.proofs.append(self.path)
        self.server.tool_barrier.wait(timeout=30)
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"TOOL_BARRIER_OK")

    def request_terminal(self, req, tag):
        # A fixed local-only command; no user input or external network.
        assert tag in {"PROBE_A", "PROBE_B", "PROBE_C"}
        command = f"pwd; curl --fail --silent --max-time 35 http://127.0.0.1:{self.server.server_port}/proof/{tag}"
        action = {
            "id": "proof-" + tag,
            "type": "function",
            "function": {
                "name": "terminal",
                "arguments": json.dumps({"command": command, "timeout": 40}),
            },
        }
        return self.issue(req, tag, action)

    def issue(self, req, tag, action):
        msg = {"role": "assistant", "content": None, "tool_calls": [action]}
        if req.get("stream"):
            action["index"] = 0
        obj = {
            "id": "fixture-" + tag,
            "model": req["model"],
            "object": "chat.completion.chunk"
            if req.get("stream")
            else "chat.completion",
            "choices": [
                {
                    "index": 0,
                    "delta" if req.get("stream") else "message": msg,
                    "finish_reason": "tool_calls",
                }
            ],
        }
        raw = json.dumps(obj)
        if req.get("stream"):
            raw = "data: " + raw + "\n\ndata: [DONE]\n\n"
        self.send_response(200)
        self.send_header(
            "Content-Type",
            "text/event-stream" if req.get("stream") else "application/json",
        )
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw.encode())

    def do_POST(self):
        from io import BytesIO

        srv = self.server
        raw = self.rfile.read(int(self.headers["Content-Length"]))
        if self.path.startswith("/v1/"):
            req = json.loads(raw)
            prompts = [
                str(row.get("content"))
                for row in req.get("messages", [])
                if row["role"] == "user"
            ]
            import re

            tags = re.findall(r"PROBE_[A-Z_]+", prompts[-1] if prompts else "")
            tag = tags[-1] if tags else ""
            if tag.startswith("PROBE_"):
                if tag in {"PROBE_A", "PROBE_B", "PROBE_C"}:
                    outputs = [
                        str(row.get("content"))
                        for row in req["messages"]
                        if row["role"] == "tool"
                    ]
                    if not outputs:
                        srv.seen.append((tag, req))
                        srv.barrier.wait(35)
                        if srv.with_tools:
                            return self.request_terminal(req, tag)
                    if tag == "PROBE_A" and len(outputs) in (1, 2):
                        names = {x["function"]["name"] for x in req.get("tools", [])}
                        ping = "mcp__ttrfixture__ttr_ping"
                        if ping in names and len(outputs) == 1:
                            method, params = ping, {}
                        elif "tool_describe" in names and len(outputs) == 1:
                            method, params = "tool_describe", {"names": [ping]}
                        elif "tool_call" in names and "MCP_PROOF_OK" not in outputs[-1]:
                            method, params = (
                                "tool_call",
                                {"calls": [{"name": ping, "arguments": {}}]},
                            )
                        else:
                            method = None
                        if method:
                            return self.issue(
                                req,
                                tag,
                                dict(
                                    id=f"mcp-proof-{len(outputs)}",
                                    type="function",
                                    function=dict(
                                        name=method, arguments=json.dumps(params)
                                    ),
                                ),
                            )
                    srv.results[tag] = outputs
                else:
                    srv.seen.append((tag, req))
            old = self.rfile
            try:
                self.rfile = BytesIO(raw)
                return super().do_POST()
            finally:
                self.rfile = old
        verb = self.path.split("/")[-1].lower()
        form = {k: v[0] for k, v in parse_qs(raw.decode()).items()}
        result = True
        if verb == "getme":
            result = BOT
        elif verb == "getupdates":
            srv.polling.set()
            try:
                result = srv.inbox.get(timeout=0.25)
            except Empty:
                result = []
        elif verb == "getwebhookinfo":
            result = {
                "url": "",
                "has_custom_certificate": False,
                "pending_update_count": 0,
            }
        elif verb == "getmycommands":
            result = []
        elif verb == "sendchataction":
            srv.actions.append(form)
        elif verb == "sendmessage":
            result = {
                "message_id": 500 + len(srv.replies),
                "date": int(time.time()),
                "chat": CHAT,
                "from": BOT,
                "text": form["text"],
            }
            if CHAT["is_forum"]:
                result.update(message_thread_id=75, is_topic_message=True)
            srv.replies.append((form, result))
        data = json.dumps({"ok": True, "result": result}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        try:
            self.wfile.write(data)
        except (BrokenPipeError, ConnectionResetError):
            if verb != "getupdates":
                raise  # stopping the temporary daemon cancels long polling


@pytest.mark.parametrize(
    "profile,with_tools",
    [
        pytest.param("qa-dev", False, id="group-only-no-tools"),
        pytest.param("qa-dev", True, id="isolated-tools"),
        pytest.param("qa-test", False, id="qa-test"),
        pytest.param("qa-uat", False, id="qa-uat"),
        pytest.param("qa-prod", False, id="qa-prod"),
    ],
)
def test_wire(tmp_path, profile, with_tools, monkeypatch):
    monkeypatch.setitem(CHAT, "is_forum", False)
    source = Path(os.environ["H"])
    root = tmp_path / "state"
    home = root / "profiles" / profile
    user = tmp_path / "user"
    user.mkdir()
    root.mkdir(mode=0o700)
    home.mkdir(mode=0o700, parents=True)
    sibling = root / "profiles" / "other"
    sibling.mkdir()
    peer = ThreadingHTTPServer(("127.0.0.1", 0), LocalPeer)
    peer.with_tools = with_tools
    peer.inbox = Queue()
    peer.polling = threading.Event()
    peer.replies = []
    peer.actions = []
    peer.seen = []
    peer.requests = []
    peer.barrier = threading.Barrier(3)
    peer.proofs = []
    peer.results = {}
    peer.tool_barrier = threading.Barrier(3)
    thread = threading.Thread(target=peer.serve_forever, daemon=True)
    thread.start()
    url = f"http://127.0.0.1:{peer.server_port}"
    cfg = {
        "gateway": {"multiplex_profiles": True},
        "model": {
            "provider": "custom",
            "default": "fixture",
            "base_url": url + "/v1",
            "context_length": 131072,
        },
        "auxiliary": {"title_generation": {"enabled": False}},
        "platform_toolsets": {
            "cli": ["file"],
            "telegram": ["terminal", "skills", "ttrfixture"] if with_tools else [],
        },
        "streaming": {"enabled": False},
        "memory": {"memory_enabled": False, "user_profile_enabled": False},
        "display": {"tool_progress": "off", "interim_assistant_messages": False},
        "terminal": {"env_type": "local"},
    }
    for path in (root, sibling):
        (path / "config.yaml").write_text(json.dumps(cfg))
    settings = dict(
        bot_id=42,
        chat_ids=[CHAT["id"]],
        max_parallel=3,
    )
    cfg.update(
        mcp_servers={
            "ttrfixture": {
                "command": sys.executable,
                "args": [str(Path("tests/fixture_mcp.py").resolve())],
            }
        },
        plugins={"enabled": [NAME]},
        approvals={"mode": "smart", "single_query_mode": "deny"},
        telegram={
            "require_mention": True,
            "allowed_chats": str(CHAT["id"]),
            "group_allowed_chats": CHAT["id"],
            "observe_unmentioned_group_messages": False,
        },
        platforms={
            "telegram": {
                "enabled": True,
                "extra": {
                    "base_url": url + "/bot",
                    "base_file_url": url + "/file/bot",
                    "group_topics": [
                        {
                            "chat_id": CHAT["id"],
                            "topics": [
                                {
                                    "thread_id": idx,
                                    "name": "Native topic",
                                    "skill": "ttr-readonly-fixture",
                                }
                                for idx in (75, 76)
                            ],
                        }
                    ],
                },
            }
        },
    )
    if not with_tools:
        cfg["mcp_servers"] = {}
    (home / "config.yaml").write_text(json.dumps(cfg))
    data = home / "plugin-data" / NAME
    data.mkdir(parents=True, mode=0o700)
    (data / "router.json").write_text(json.dumps(settings))
    skill = home / "skills" / "ttr-readonly-fixture" / "SKILL.md"
    skill.parent.mkdir(parents=True)
    skill.write_text(
        "---\nname: ttr-readonly-fixture\ndescription: Source for indexed fixture.\n---\nTTR_NATIVE_SKILL_BODY"
    )
    (home / "SOUL.md").write_text("You are ROUTER_PROFILE_IDENTITY.")
    (root / "SOUL.md").write_text("WRONG_PROFILE_IDENTITY")
    (home / "memories").mkdir(exist_ok=True)
    (home / "memories" / "MEMORY.md").write_text("SHARED_MEMORY_MUST_NOT_APPEAR")
    (home / ".env").write_text(
        f"TELEGRAM_HOME_CHANNEL={CHAT['id']}\nHERMES_TELEGRAM_DISABLE_FALLBACK_IPS=1\n"
        "TELEGRAM_BOT_TOKEN=42:OFFLINE_FIXTURE_ONLY\nOPENAI_API_KEY=loopback-only\n"
    )
    subprocess.run([sys.executable, "scripts/build_zip.py", str(tmp_path)], check=True)
    archive = next(tmp_path.glob("telegram-task-router-*.zip"))

    def protected():
        return {
            str(f.relative_to(root)): f.read_bytes()
            for f in (
                skill,
                home / "config.yaml",
                home / "SOUL.md",
                data / "router.json",
                sibling / "config.yaml",
                root / "config.yaml",
            )
        }

    before = protected()

    def install_release():
        with zipfile.ZipFile(archive) as package:
            assert package.testzip() is None
            package.extractall(home / "plugins")

    install_release()
    env = child_env()
    env.update(
        HOME=str(user),
        USERPROFILE=str(user),
        HERMES_HOME=str(root),
        PYTHONPATH=str(source),
        OPENAI_API_KEY="loopback-only",
        OPENAI_BASE_URL=url + "/v1",
    )
    mapping = home / "plugin-data" / NAME / "router.sqlite3"

    def done(n):
        if not mapping.is_file():
            return False
        with sqlite3.connect(f"file:{mapping}?mode=ro", uri=True) as db:
            return (
                db.execute("SELECT count(*) FROM msg WHERE state='done'").fetchone()[0]
                == n
            )

    try:
        with daemon(source, root, env, barrier=False) as (_, d1):
            assert peer.polling.wait(15), "Telegram polling not ready"
            assert mapping.is_file(), "plugin not active"
            a = update(11, "PROBE_A")
            a2 = update(12, "PROBE_FOLLOW", a["message"], mention=False)
            peer.inbox.put(
                [
                    a,
                    a2,
                    update(13, "PROBE_B"),
                    update(14, "PROBE_C"),
                    update(15, "PROBE_SKIP", mention=False),
                    update(
                        16,
                        "PROBE_NO",
                        actor={**HUMAN, "id": 8},
                        mention=False,
                    ),
                ]
            )
            wait_until(
                lambda: done(4),
                timeout=45,
                what="three independent questions and one follow-up",
            )
            assert len(peer.replies) == 4 and not peer.barrier.broken, [
                (x.get("reply_parameters"), x.get("text", "")[:48])
                for x, _ in peer.replies
            ]
            with sqlite3.connect(f"file:{mapping}?mode=ro", uri=True) as db:
                created = dict(db.execute("SELECT sid,id FROM task"))
            with sqlite3.connect(f"file:{home / 'state.db'}?mode=ro", uri=True) as db:
                for sid, task in created.items():
                    key = db.execute(
                        "SELECT session_key FROM sessions WHERE id=?", (sid,)
                    ).fetchone()[0]
                    assert key.startswith(
                        f"agent:{profile}:telegram:thread:{CHAT['id']}:ttr-{task}"
                    )
                    assert db.execute(
                        "SELECT source,created_source FROM sessions WHERE id=?", (sid,)
                    ).fetchone() == ("telegram", "telegram")
            assert peer.actions and all(
                a["action"] == "typing"
                and int(a["chat_id"]) == CHAT["id"]
                and a.get("message_thread_id") == ("75" if CHAT["is_forum"] else None)
                for a in peer.actions
            )
            if with_tools:
                assert (
                    sorted(peer.proofs) == ["/proof/PROBE_" + tag for tag in "ABC"]
                    and not peer.tool_barrier.broken
                )
                with sqlite3.connect(f"file:{mapping}?mode=ro", uri=True) as db:
                    tasks = dict(db.execute("SELECT root,id FROM task"))
                for mid, tag in [(11, "PROBE_A"), (13, "PROBE_B"), (14, "PROBE_C")]:
                    out = " ".join(peer.results[tag])
                    assert "TOOL_BARRIER_OK" in out
                    assert str(mapping.parent / "work" / tasks[mid]) not in out
                assert all(
                    "terminal" in {t["function"]["name"] for t in row["tools"]}
                    for _, row in peer.seen
                )
                assert "MCP_PROOF_OK" in " ".join(peer.results["PROBE_A"]), [
                    t["function"]["name"] for t in peer.seen[0][1]["tools"]
                ]
            else:
                assert not peer.proofs
                assert all(not req.get("tools") for _, req in peer.seen)
            assert all(
                "SHARED_MEMORY_MUST_NOT_APPEAR" not in json.dumps(req["messages"])
                for _, req in peer.seen
            )
            assert {k for k, _ in peer.seen[:3]} == {"PROBE_A", "PROBE_B", "PROBE_C"}
            assert [k for k, _ in peer.seen[3:]] == ["PROBE_FOLLOW"]
            by_anchor = {
                json.loads(f["reply_parameters"])["message_id"]: m
                for f, m in peer.replies
            }
            assert set(by_anchor) == {11, 12, 13, 14}
            for mid, tag in [
                (11, "PROBE_A"),
                (12, "PROBE_FOLLOW"),
                (13, "PROBE_B"),
                (14, "PROBE_C"),
            ]:
                assert tag in by_anchor[mid]["text"].replace("\\", "")
            assert all(
                f.get("message_thread_id") == ("75" if CHAT["is_forum"] else None)
                and int(f["chat_id"]) == CHAT["id"]
                for f, _ in peer.replies
            )
            if not with_tools:
                from test_mux import seed_legacy

                legacy = asyncio.run(seed_legacy(home, CHAT["id"]))
        assert protected() == before
        (home / "plugins" / NAME).rename(tmp_path / "previous")
        install_release()
        peer.polling.clear()
        with daemon(source, root, env, barrier=False) as (_, d2):
            assert d2["instance_id"] != d1["instance_id"] and peer.polling.wait(15)
            parent = by_anchor[11]
            peer.inbox.put(
                [
                    update(
                        19,
                        "PROBE_NO",
                        a["message"],
                        actor={**HUMAN, "id": 8},
                        mention=False,
                    ),
                    update(
                        20,
                        "PROBE_SKIP",
                        {**a["message"], "message_id": 9999},
                        mention=False,
                    ),
                    update(21, "PROBE_MENTIONED", a["message"]),
                    update(22, "PROBE_RESUME", parent, mention=False),
                ]
            )
            wait_until(
                lambda: done(6 if with_tools else 7),
                timeout=60,
                what="cold Telegram resume",
            )
            assert len(peer.replies) == 6
            for _, request in peer.seen:
                messages = request["messages"]
                prompt = json.dumps([m for m in messages if m["role"] == "system"])
                assert prompt.count("ROUTER_PROFILE_IDENTITY") == 1
                assert "You are Hermes Agent" not in prompt
                assert "WRONG_PROFILE_IDENTITY" not in prompt
                assert "SHARED_MEMORY_MUST_NOT_APPEAR" not in json.dumps(messages)
                assert all(
                    "ROUTER_PROFILE_IDENTITY" not in str(m)
                    for m in messages
                    if m["role"] == "user"
                )
            assert [tag for tag, _ in peer.seen[4:]] == [
                "PROBE_MENTIONED",
                "PROBE_RESUME",
            ]
            assert (
                json.loads(peer.replies[-2][0]["reply_parameters"])["message_id"] == 21
            )
            if not with_tools:
                assert not peer.seen[-1][1].get("tools")
            text = json.dumps(peer.seen[-1][1]["messages"])
            assert all(
                word in text for word in ("PROBE_A", "PROBE_FOLLOW", "PROBE_MENTIONED")
            )
            assert all(
                word not in text
                for word in ("PROBE_B", "PROBE_C", "PROBE_SKIP", "PROBE_NO")
            )
            with sqlite3.connect(f"file:{mapping}?mode=ro", uri=True) as db:
                assert db.execute(
                    "SELECT count(DISTINCT sid) FROM task WHERE root>=11"
                ).fetchone() == (3,)
                assert db.execute(
                    "SELECT count(DISTINCT task) FROM msg WHERE mid IN (11,12,21,22)"
                ).fetchone() == (1,)
                assert db.execute(
                    "SELECT count(*) FROM msg WHERE mid IN (15,16,19,20)"
                ).fetchone() == (0,)
            assert not (sibling / "plugin-data" / NAME).exists()
            assert not (data / "work").exists()
            assert protected() == before
            if with_tools:
                assert "ttr-readonly-fixture" in json.dumps(peer.seen[0][1]["messages"])
            assert not (root / "plugin-data" / NAME).exists()
            assert {Path(p["home"]).resolve() for p in d2["served_profiles"]} == {
                root.resolve(),
                home.resolve(),
                sibling.resolve(),
            }
            assert (
                json.loads(peer.replies[-1][0]["reply_parameters"])["message_id"] == 22
            )
            if not with_tools:
                from test_mux import assert_upgrade

                # A nonempty group triggers v1.1.0's peer recovery. Unlike
                # the concurrent cold start, the next task has history to steal.
                peer.inbox.put([update(23, "PROBE_INDEPENDENT")])
                wait_until(
                    lambda: any(tag == "PROBE_INDEPENDENT" for tag, _ in peer.seen),
                    timeout=15,
                    what="independent question after existing history",
                )
                fresh = json.dumps(peer.seen[-1][1]["messages"])
                assert "PROBE_INDEPENDENT" in fresh
                assert not any(
                    old_tag in fresh
                    for old_tag in ("PROBE_A", "PROBE_B", "PROBE_C", "PROBE_RESUME")
                ), "an unrelated group's existing conversation was reused"
                wait_until(lambda: done(8), timeout=15, what="fresh reply")
                assert (
                    json.loads(peer.replies[-1][0]["reply_parameters"])["message_id"]
                    == 23
                )
                with sqlite3.connect(f"file:{mapping}?mode=ro", uri=True) as db:
                    assert db.execute(
                        "SELECT count(DISTINCT sid) FROM task"
                    ).fetchone() == (5,)

                old = update(2, "LEGACY_HISTORY")["message"]
                peer.inbox.put([update(25, "PROBE_LEGACY", old, mention=False)])
                wait_until(lambda: done(9), timeout=25, what="legacy handoff")
                assert_upgrade(home, legacy, peer.seen[-1][1])
                assert (
                    json.loads(peer.replies[-1][0]["reply_parameters"])["message_id"]
                    == 25
                )
                # The legacy mount must not switch or end the preceding task.
                peer.inbox.put(
                    [
                        update(
                            26,
                            "PROBE_AGAIN",
                            update(23, "PROBE_INDEPENDENT")["message"],
                            mention=False,
                        )
                    ]
                )
                wait_until(
                    lambda: done(10),
                    timeout=15,
                    what="original route survives legacy handoff",
                )
                follow = json.dumps(peer.seen[-1][1]["messages"])
                assert "PROBE_INDEPENDENT" in follow and "LEGACY_HISTORY" not in follow
                assert (
                    json.loads(peer.replies[-1][0]["reply_parameters"])["message_id"]
                    == 26
                )
                # Another group member is routed under the same profile's
                # ordinary permissions, never into the first member's task.
                actor = {**HUMAN, "id": 8}
                other = update(30, "PROBE_OTHER", actor=actor)
                peer.inbox.put(
                    [
                        other,
                        update(
                            31,
                            "PROBE_MEMBER",
                            other["message"],
                            actor=actor,
                            mention=False,
                        ),
                    ]
                )
                wait_until(
                    lambda: done(12),
                    timeout=25,
                    what="second group member and follow-up",
                )
                assert [tag for tag, _ in peer.seen[-2:]] == [
                    "PROBE_OTHER",
                    "PROBE_MEMBER",
                ]
                history = json.dumps(peer.seen[-1][1]["messages"])
                assert "PROBE_OTHER" in history and "PROBE_INDEPENDENT" not in history
                with sqlite3.connect(f"file:{mapping}?mode=ro", uri=True) as db:
                    member = db.execute(
                        "SELECT actor,task FROM msg WHERE mid IN (30,31)"
                    ).fetchall()
                    assert (
                        len(member) == 2
                        and member[0] == member[1]
                        and member[0][0] == 8
                    )
                    assert not db.execute(
                        "SELECT 1 FROM msg WHERE actor=4 AND task=?", (member[0][1],)
                    ).fetchone()
                assert [
                    json.loads(f["reply_parameters"])["message_id"]
                    for f, _ in peer.replies[-2:]
                ] == [30, 31]
            if with_tools:
                topic = update(27, "PROBE_TOPIC")
                topic["message"].update(
                    chat={**CHAT, "is_forum": True},
                    is_topic_message=True,
                    message_thread_id=75,
                )
                peer.inbox.put([topic])
                wait_until(
                    lambda: len(peer.replies) >= 7,
                    timeout=25,
                    what="native skill topic",
                )
                assert [tag for tag, _ in peer.seen].count("PROBE_TOPIC") == 1

                def native_signature(req, mid):
                    with sqlite3.connect(
                        f"file:{home / 'state.db'}?mode=ro", uri=True
                    ) as db:
                        admission = db.execute(
                            "SELECT status,outcome,json_extract(payload_json,'$.native_text_v1.event.auto_skill') FROM session_admissions WHERE request_id=?",
                            (str(mid),),
                        ).fetchall()
                    assert admission == [
                        ("terminal", "completed", "ttr-readonly-fixture")
                    ]
                    return (
                        req["model"],
                        sorted(t["function"]["name"] for t in req["tools"]),
                        "TTR_NATIVE_SKILL_BODY" in json.dumps(req["messages"]),
                        "ROUTER_PROFILE_IDENTITY" in json.dumps(req["messages"]),
                    )

                topic_signature = native_signature(peer.seen[-1][1], 27)
                assert peer.replies[-1][0]["message_thread_id"] == "75"
                with sqlite3.connect(f"file:{mapping}?mode=ro", uri=True) as db:
                    assert not db.execute("select 1 from msg where mid=27").fetchall()
        (home / "plugins" / NAME).rename(tmp_path / "uninstalled")
        assert protected() == before and mapping.exists()
        if with_tools:
            # v1.1.0 may defer a topic's payload even on a new route. Compare
            # a second, equally bound topic with the router uninstalled.
            peer.polling.clear()
            with daemon(source, root, env, barrier=False):
                assert peer.polling.wait(15)
                plain = update(28, "PROBE_NATIVE")
                plain["message"].update(
                    chat={**CHAT, "is_forum": True},
                    is_topic_message=True,
                    message_thread_id=76,
                )
                peer.inbox.put([plain])
                wait_until(
                    lambda: len(peer.replies) >= 8,
                    timeout=25,
                    what="native control topic",
                )
                assert [tag for tag, _ in peer.seen].count("PROBE_NATIVE") == 1
                assert native_signature(peer.seen[-1][1], 28) == topic_signature
                assert peer.replies[-1][0]["message_thread_id"] == "76"
                assert (
                    sorted(t["function"]["name"] for t in peer.seen[0][1]["tools"])
                    == topic_signature[1]
                )
            assert protected() == before
    finally:
        peer.shutdown()
        peer.server_close()
        thread.join(5)

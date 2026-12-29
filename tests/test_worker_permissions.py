from helpers import tool_reply

from klauso.harness import tool_dispatch_sync
from klauso.harness.events import bus
from klauso.tools.permissions import check_permission_sync

RULES = {
    "always_deny": [{"pattern": "sudo", "reason": "no root"}],
    "always_allow": [],
    "ask_user": [{"pattern": "^git\\b", "reason": "git needs a yes"}],
}


def test_ask_user_rule_denies_when_nobody_can_answer():
    ok, reason = check_permission_sync("bash", "git push", RULES, interactive=False)
    assert not ok and "git needs a yes" in reason


def test_background_dispatch_applies_rules(monkeypatch):
    monkeypatch.setattr(tool_dispatch_sync, "load_rules", lambda: RULES)
    denied = []
    bus.on("permission_denied", lambda event, **p: denied.append(p["tool"]))
    ran = []
    dispatch = {"bash": lambda inp: ran.append(inp["command"]) or "ran"}

    for command in ("sudo ls", "git push"):
        out = tool_dispatch_sync.dispatch_tools_sync(tool_reply("bash", {"command": command}).content, dispatch)
        assert out[0]["is_error"] and out[0]["content"].startswith("Denied")
    out = tool_dispatch_sync.dispatch_tools_sync(tool_reply("bash", {"command": "echo hi"}).content, dispatch)

    assert out[0]["content"] == "ran"
    assert ran == ["echo hi"]
    assert denied == ["bash", "bash"]

import asyncio
import socket
import subprocess
import sys
import time
from pathlib import Path

import pytest
import yaml

from klauso.harness import mcp_runtime

SERVER = Path(__file__).parent / "fixtures" / "echo_mcp_server.py"


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture
def http_server(request):
    mode = request.param
    port = free_port()
    proc = subprocess.Popen([sys.executable, str(SERVER), mode, str(port)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    deadline = time.monotonic() + 15
    while time.monotonic() < deadline:
        try:
            socket.create_connection(("127.0.0.1", port), timeout=0.2).close()
            break
        except OSError:
            time.sleep(0.1)
    yield mode, port
    proc.terminate()
    proc.wait(timeout=10)


def run_echo(tmp_path, monkeypatch, server_cfg) -> tuple[list[str], str]:
    cfg = tmp_path / "mcp_config.yaml"
    cfg.write_text(yaml.safe_dump({"servers": [server_cfg]}))
    monkeypatch.setattr(mcp_runtime, "_CONFIG_PATH", cfg)

    async def go():
        async with mcp_runtime.mcp_lifespan() as tools:
            names = [t["name"] for t in tools]
            return names, await mcp_runtime.execute_mcp_tool("mcp__echo__echo", {"text": "hi"})

    return asyncio.run(go())


def test_stdio(tmp_path, monkeypatch):
    names, out = run_echo(tmp_path, monkeypatch, {"name": "echo", "transport": "stdio", "command": sys.executable, "args": [str(SERVER)]})
    assert names == ["mcp__echo__echo"] and out == "echo: hi"


@pytest.mark.parametrize("http_server", ["streamable-http", "sse"], indirect=True)
def test_remote(tmp_path, monkeypatch, http_server):
    mode, port = http_server
    monkeypatch.setenv("ECHO_TOKEN", "t0ken")
    cfg = {
        "name": "echo",
        "transport": "http" if mode == "streamable-http" else "sse",
        "url": f"http://127.0.0.1:{port}/mcp" if mode == "streamable-http" else f"http://127.0.0.1:{port}/sse",
        "headers": {"Authorization": "Bearer ${ECHO_TOKEN}"},
    }
    names, out = run_echo(tmp_path, monkeypatch, cfg)
    assert names == ["mcp__echo__echo"] and out == "echo: hi"

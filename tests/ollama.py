"""The fake Ollama is a real HTTP server. It sends chunks over HTTP/1.1, as Ollama does."""

import json
import socket
import sys
import threading
import time
from collections.abc import Generator, Iterable
from contextlib import contextmanager
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Literal

MODEL = "gemma4:e4b"


def stream(content: str, done_reason: str = "stop") -> list[object]:
    half = len(content) // 2
    return [
        *(
            {"message": {"role": "assistant", "content": part}, "done": False}
            for part in (content[:half], content[half:])
        ),
        {"message": {"role": "assistant", "content": ""}, "done": True, "done_reason": done_reason},
    ]


def answer(summary: object = "Uv is fast.", tags: object = ("python",)) -> list[object]:
    return stream(json.dumps({"summary": summary, "tags": tags}))


def installed(*names: str) -> dict[str, object]:
    """The reply of `GET /api/tags`. The keys are from docs/api.md of Ollama (checked 2026-12-26)."""
    return {"models": [{"name": name, "model": name, "size": 9608350718, "details": {}} for name in names]}


def _open_gate() -> threading.Event:
    gate = threading.Event()
    gate.set()
    return gate


@dataclass
class FakeOllama:
    url: str = ""
    status: int = 200
    lines: Iterable[object] = field(default_factory=answer)
    models: object = field(default_factory=lambda: installed(MODEL))
    then: Literal["end", "drop", "wait"] = "end"
    silent: bool = False
    delay_s: float = 0
    gate: threading.Event = field(default_factory=_open_gate)
    requests: list[dict[str, Any]] = field(default_factory=list)
    waits: threading.Event = field(default_factory=threading.Event)
    client_left: threading.Event = field(default_factory=threading.Event)


def closed_port_url() -> str:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return f"http://127.0.0.1:{sock.getsockname()[1]}"


@contextmanager
def fake_ollama(fake: FakeOllama | None = None) -> Generator[FakeOllama]:
    fake = fake or FakeOllama()

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, format: str, *args: object) -> None:
            pass

        def do_GET(self) -> None:
            fake.requests.append({"path": self.path})
            self.reply([fake.models])

        def do_POST(self) -> None:
            body = self.rfile.read(int(self.headers["Content-Length"]))
            fake.requests.append({"path": self.path, **json.loads(body)})
            self.reply(fake.lines)

        def reply(self, lines: Iterable[object]) -> None:
            self.close_connection = True
            if fake.silent:
                return self.wait()
            time.sleep(fake.delay_s)
            fake.gate.wait(10)
            self.send_response(fake.status)
            self.send_header("Transfer-Encoding", "chunked")
            self.end_headers()
            for line in lines:
                data = line if isinstance(line, bytes) else json.dumps(line).encode() + b"\n"
                self.wfile.write(b"%x\r\n%s\r\n" % (len(data), data))
            if fake.then == "end":
                self.wfile.write(b"0\r\n\r\n")
            elif fake.then == "wait":
                self.wait()

        def wait(self) -> None:
            fake.waits.set()
            if not self.connection.recv(1):
                fake.client_left.set()

    class Server(ThreadingHTTPServer):
        def handle_error(self, request: Any, client_address: Any) -> None:
            if not isinstance(sys.exception(), ConnectionError):
                super().handle_error(request, client_address)

    server = Server(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True).start()
    fake.url = f"http://127.0.0.1:{server.server_port}"
    yield fake
    server.shutdown()
    server.server_close()


def use_ollama(config: Path, url: str) -> None:
    config.mkdir(parents=True, exist_ok=True)
    with (config / "config.toml").open("a") as file:
        file.write(f'[ollama]\nmodel = "{MODEL}"\nurl = "{url}"\n')

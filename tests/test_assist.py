"""The fake Ollama is a real HTTP server. It sends chunks over HTTP/1.1, as Ollama does."""

import json
import socket
import threading
import time
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Literal

import pytest

from smolreader import assist
from smolreader.assist import AssistCall, Assisted, AssistFailed, Ollama
from smolreader.model import Article, Assist, UrlKey

LONG_TEXT = "# Uv\n\n" + "Uv installs packages. " * 20_000 + "The last words."
PROMPT_TOO_LONG = "the prompt is longer than the context length currently available to the model; shorten the prompt"


def article(markdown: str = LONG_TEXT) -> Article:
    return Article(UrlKey("a.org/uv"), "https://a.org/uv", "Uv is fast", None, None, markdown, len(markdown.split()))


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


@dataclass
class FakeOllama:
    """`lines` are JSON values, or bytes to send as they are. `then` is what comes after them."""

    url: str = ""
    status: int = 200
    lines: list[object] = field(default_factory=answer)
    then: Literal["end", "drop", "wait"] = "end"
    silent: bool = False
    delay_s: float = 0
    requests: list[dict[str, Any]] = field(default_factory=list)
    waits: threading.Event = field(default_factory=threading.Event)
    client_left: threading.Event = field(default_factory=threading.Event)


@pytest.fixture
def ollama() -> Iterator[FakeOllama]:
    fake = FakeOllama()

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, format: str, *args: object) -> None:
            pass

        def do_POST(self) -> None:
            body = self.rfile.read(int(self.headers["Content-Length"]))
            fake.requests.append({"path": self.path, **json.loads(body)})
            self.close_connection = True
            if fake.silent:
                return self.wait()
            time.sleep(fake.delay_s)
            self.send_response(fake.status)
            self.send_header("Transfer-Encoding", "chunked")
            self.end_headers()
            for line in fake.lines:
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

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True).start()
    fake.url = f"http://127.0.0.1:{server.server_port}"
    yield fake
    server.shutdown()
    server.server_close()


def call(url: str, known_tags: tuple[str, ...] = (), markdown: str = LONG_TEXT, timeout_s: float = 5) -> AssistCall:
    return AssistCall(Ollama(url, "gemma3:12b", 16384), article(markdown), known_tags, timeout_s)


def failure(assisted: Assisted) -> AssistFailed:
    assert isinstance(assisted, AssistFailed)
    return assisted


def closed_port_url() -> str:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return f"http://127.0.0.1:{sock.getsockname()[1]}"


def test_gives_the_summary_and_tags(ollama):
    assert call(ollama.url).run() == Assist("Uv is fast.", ("python",), "gemma3:12b")


def test_sends_the_whole_article_and_stops_silent_cuts(ollama):
    call(ollama.url, tuple(f"tag{n}" for n in range(201))).run()
    [request] = ollama.requests
    system, user = request.pop("messages")
    schema = request.pop("format")
    assert request == {
        "path": "/api/chat",
        "model": "gemma3:12b",
        "stream": True,
        "think": False,
        "truncate": False,
        "shift": False,
        "options": {"num_ctx": 16384},
    }
    assert schema["required"] == ["summary", "tags"] and schema["properties"]["tags"]["maxItems"] == 4
    assert (system["role"], user["role"]) == ("system", "user")
    assert '"summary"' in system["content"] and '"tags"' in system["content"]
    assert "Uv is fast" in user["content"] and user["content"].endswith(LONG_TEXT)
    assert "tag0, tag1," in user["content"] and "tag199" in user["content"] and "tag200" not in user["content"]


@pytest.mark.parametrize("base, path", [("/", "/api/chat"), ("/llm", "/llm/api/chat"), ("/llm/", "/llm/api/chat")])
def test_the_address_can_have_a_path(ollama, base, path):
    assert isinstance(call(ollama.url + base).run(), Assist)
    assert ollama.requests[0]["path"] == path


def test_ignores_a_proxy_in_the_environment(ollama, monkeypatch):
    for name in ("http_proxy", "HTTP_PROXY", "all_proxy", "ALL_PROXY"):
        monkeypatch.setenv(name, closed_port_url())
    for name in ("no_proxy", "NO_PROXY"):
        monkeypatch.delenv(name, raising=False)
    assert isinstance(call(ollama.url).run(), Assist)


@pytest.mark.parametrize("url", [None, "file:///etc/passwd", "localhost:11434", "http://a..b", "http://127.0.0.1:1/é"])
def test_ollama_off_or_a_bad_address_is_unreachable(url):
    url = url or closed_port_url()  # Not in the list above, because each process that runs tests needs the same names.
    assert failure(call(url).run()).reason == "unreachable"


@pytest.mark.parametrize(
    "status, body, reason, detail",
    [
        (404, {"error": "model 'gemma3:12b' not found"}, "no_model", "HTTP 404: model 'gemma3:12b' not found"),
        (400, {"error": PROMPT_TOO_LONG}, "too_long", f"HTTP 400: {PROMPT_TOO_LONG}"),
        (
            400,
            {"error": "request (90 tokens) exceeds the available context size (64 tokens)"},
            "too_long",
            "HTTP 400: request (90 tokens) exceeds the available context size (64 tokens)",
        ),
        (500, {"error": "\x1b[31mout of\nmemory\ud800"}, "bad_reply", "HTTP 500: out of memory"),
        (404, b"404 page not found", "bad_reply", "HTTP 404: 404 page not found"),
        (502, b"Bad gateway", "bad_reply", "HTTP 502: Bad gateway"),
        (302, b"", "bad_reply", "HTTP 302"),
    ],
)
def test_an_error_status(ollama, status, body, reason, detail):
    ollama.status = status
    ollama.lines = [body] if body else []
    assert call(ollama.url).run() == AssistFailed(reason, detail)


@pytest.mark.parametrize(
    "lines, reason",
    [
        ([*answer()[:1], {"error": PROMPT_TOO_LONG}], "too_long"),
        ([*answer()[:1], {"error": "the model stopped"}], "bad_reply"),
        (stream('{"summary": "Uv is', done_reason="length"), "too_long"),
        (answer()[:2], "bad_reply"),
        ([], "bad_reply"),
        ([b"<html>\n"], "bad_reply"),
        ([b"[" * 200_000 + b"\n"], "bad_reply"),
        ([["done"]], "bad_reply"),
        (stream("Uv is fast."), "bad_reply"),
        (stream('["Uv is fast."]'), "bad_reply"),
        (stream('{"summary": "Uv is fast."}'), "bad_reply"),
        (answer(summary=None), "bad_reply"),
        (answer(tags="python"), "bad_reply"),
        (answer(tags=["python", 3]), "bad_reply"),
        (answer(summary=" \x1b[0m\ud800\n"), "bad_reply"),
    ],
)
def test_a_reply_that_is_not_usable(ollama, lines, reason):
    ollama.lines = lines
    assert failure(call(ollama.url).run()).reason == reason


def test_a_detail_is_short(ollama):
    ollama.lines = stream("word " * 10_000)
    assert len(failure(call(ollama.url).run()).detail) <= 200


def test_a_dropped_connection_is_unreachable(ollama):
    ollama.lines, ollama.then = answer()[:1], "drop"
    assert failure(call(ollama.url).run()).reason == "unreachable"


def test_a_model_can_read_for_longer_than_the_connection_may_take(ollama, monkeypatch):
    monkeypatch.setattr(assist, "CONNECT_TIMEOUT_S", 0.1)
    ollama.delay_s = 0.4
    assert isinstance(call(ollama.url).run(), Assist)


@pytest.mark.parametrize("silent", [True, False])
def test_stops_when_ollama_sends_nothing_more(ollama, silent):
    ollama.silent, ollama.lines, ollama.then = silent, answer()[:1], "wait"
    started = time.monotonic()
    assert failure(call(ollama.url, timeout_s=0.1).run()).reason == "unreachable"
    assert time.monotonic() - started < 1
    assert ollama.client_left.wait(1)


def test_a_reply_is_safe_to_print_and_to_save(ollama):
    ollama.lines = answer("\x1b[31mUv\x1b[0m is [b]fast[/b].\nIt\ud800 caches. 🚀", ["\x1b[31mpython", "ai\ud800"])
    assert call(ollama.url).run() == Assist("Uv is [b]fast[/b]. It caches. 🚀", ("python", "ai"), "gemma3:12b")


@pytest.mark.parametrize(
    "tags, known, expected",
    [
        ([], (), ()),
        (["#Release Plan!", "c++", "dev/tools", "--", "2026"], (), ("release-plan", "c", "dev/tools")),
        (["ai", "PYTHON", "python"], ("AI", "Python", "python"), ("AI", "Python")),
        (["🚀Rocket", "new"], ("🚀rocket",), ("🚀rocket", "new")),
        (["a", "A", "b", "c", "d", "e"], (), ("a", "b", "c", "d")),
    ],
)
def test_tags_are_obsidian_tags_and_keep_the_known_spelling(ollama, tags, known, expected):
    ollama.lines = answer(tags=tags)
    assert call(ollama.url, known).run() == Assist("Uv is fast.", expected, "gemma3:12b")


def test_a_cancel_before_the_start_sends_nothing(ollama):
    early = call(ollama.url)
    early.cancel()
    assert failure(early.run()).reason == "cancelled"
    assert ollama.requests == []


@pytest.mark.parametrize("silent", [True, False], ids=["before the first byte", "in the reply"])
def test_a_cancel_wakes_the_call_and_closes_the_connection(ollama, silent):
    ollama.silent, ollama.lines, ollama.then = silent, answer()[:1], "wait"
    blocked = call(ollama.url)
    with ThreadPoolExecutor() as pool:
        result = pool.submit(blocked.run)
        assert ollama.waits.wait(5) and not result.done()
        blocked.cancel()
        assert failure(result.result(timeout=1)).reason == "cancelled"
    assert ollama.client_left.wait(1)


def test_a_cancel_after_the_end_does_nothing(ollama):
    finished = call(ollama.url)
    assert isinstance(finished.run(), Assist)
    finished.cancel()

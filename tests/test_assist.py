import time
from concurrent.futures import ThreadPoolExecutor

import pytest

from smolreader import assist
from smolreader.assist import (
    AssistCall,
    Assisted,
    AssistFailed,
    Ollama,
    clean_tags,
    find_model,
    list_models,
    with_tags_of,
)
from smolreader.model import Article, Assist, UrlKey
from tests.ollama import answer, closed_port_url, installed, stream

LONG_TEXT = "# Uv\n\n" + "Uv installs packages. " * 20_000 + "The last words."
PROMPT_TOO_LONG = "the prompt is longer than the context length currently available to the model; shorten the prompt"


def article(markdown: str = LONG_TEXT) -> Article:
    return Article(UrlKey("a.org/uv"), "https://a.org/uv", "Uv is fast", None, None, markdown, len(markdown.split()))


def call(url: str, known_tags: tuple[str, ...] = (), markdown: str = LONG_TEXT, timeout_s: float = 5) -> AssistCall:
    return AssistCall(Ollama(url, "gemma3:12b", 16384), article(markdown), known_tags, timeout_s)


def failure(assisted: Assisted) -> AssistFailed:
    assert isinstance(assisted, AssistFailed)
    return assisted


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
    assert "Uv is fast" in user["content"] and LONG_TEXT in user["content"]
    assert "language of the article" in user["content"].split(LONG_TEXT)[1]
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


@pytest.mark.parametrize(
    ("typed", "known", "expected"),
    [
        (["#SQLite", "", "Dev/Tools", "sqlite", "c++", "2026"], (), ("SQLite", "Dev/Tools", "c")),
        (["SQLITE", "New-Tag"], ("sqlite",), ("sqlite", "New-Tag")),
        (["ai"], ("AI", "Ai"), ("AI",)),
        (["a", "b", "c", "d", "e"], (), ("a", "b", "c", "d", "e")),
    ],
)
def test_a_tag_that_you_type_keeps_its_capitals_and_has_no_limit(typed, known, expected):
    assert clean_tags(typed, known) == expected


def test_a_new_summary_keeps_the_tags_that_are_there():
    new = Assist("New.", ("suggested",), "gemma4:e4b")
    assert with_tags_of(new, None) == with_tags_of(new, Assist("Old.", (), "gemma3:12b")) == new
    assert with_tags_of(new, Assist("Old.", ("mine",), "gemma3:12b")) == Assist("New.", ("mine",), "gemma4:e4b")


def test_lists_the_models_with_safe_names(ollama):
    ollama.models = installed("gemma4:e4b", "hf.co/a/b:Q4_K_M", "\x1b[31mred\x1b[0m:latest\ud800", "")
    assert list_models(ollama.url + "/llm/") == ("gemma4:e4b", "hf.co/a/b:Q4_K_M", "red:latest")
    assert ollama.requests == [{"path": "/llm/api/tags"}]


def test_ollama_with_no_models(ollama):
    ollama.models = installed()
    assert list_models(ollama.url) == ()


@pytest.mark.parametrize(
    "status, body, detail",
    [
        (500, {"error": "out of\nmemory"}, "HTTP 500: out of memory"),
        (200, b"<html>", "not a list of models: <html>"),
        (200, {"models": None}, 'not a list of models: {"models": null}'),
        (200, {"models": "x" * 2_000_000}, 'not a list of models: {"models": "xxx'),
    ],
)
def test_a_reply_that_is_not_a_list_of_models(ollama, status, body, detail):
    ollama.status, ollama.models = status, body
    found = list_models(ollama.url)
    assert isinstance(found, AssistFailed)
    assert found.reason == "bad_reply" and found.detail.startswith(detail) and len(found.detail) <= 200


def test_no_reply_with_the_models(ollama):
    ollama.silent = True
    for url in (closed_port_url(), "file:///etc/passwd", ollama.url):
        started = time.monotonic()
        found = list_models(url, timeout_s=0.1)
        assert isinstance(found, AssistFailed) and found.reason == "unreachable"
        assert time.monotonic() - started < 1


@pytest.mark.parametrize(
    ("model", "found"),
    [
        ("gemma4", "gemma4:latest"),
        ("Gemma4:E4B", "gemma4:e4b"),
        ("hf.co:443/a/b", "hf.co:443/a/b:latest"),
        ("gemma", None),
        ("gemma4:12b", None),
    ],
)
def test_finds_a_model_as_ollama_does(model, found):
    assert find_model(model, ("gemma4:e4b", "gemma4:latest", "hf.co:443/a/b:latest")) == found

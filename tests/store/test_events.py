from datetime import UTC, datetime

from smolreader.model import UrlKey
from smolreader.store.events import EventLog

NOW = datetime(2026, 12, 25, tzinfo=UTC)
A, B, C = UrlKey("a"), UrlKey("b"), UrlKey("c")


def test_the_last_mark_wins(tmp_path):
    log = EventLog(tmp_path)
    log.mark("later", A, True, NOW)
    log.mark("later", B, True, NOW)
    log.mark("later", A, False, NOW)
    log.mark("opened", A, True, NOW)
    marks = log.read()
    assert (marks.later, marks.opened, marks.hidden) == ({B}, {A}, frozenset())


def test_marks_follow_an_article_to_its_main_address(tmp_path):
    log = EventLog(tmp_path)
    log.mark("later", A, True, NOW)
    log.same_as(A, B, NOW)
    log.same_as(B, C, NOW)
    marks = log.read()
    assert marks.main_key(A) == C
    assert marks.later == {C}


def test_two_addresses_that_name_each_other_make_no_loop(tmp_path):
    log = EventLog(tmp_path)
    log.same_as(A, B, NOW)
    log.same_as(B, A, NOW)
    marks = log.read()
    assert marks.main_key(A) == marks.main_key(B) == B


def test_skips_a_line_that_it_does_not_know(tmp_path):
    log = EventLog(tmp_path)
    log.mark("hidden", A, True, NOW)
    with log.path.open("ab") as file:
        file.write(b'{"type": "new kind", "key": "b"}\n{"type": "hidden"}\n')
    assert log.read().hidden == {A}

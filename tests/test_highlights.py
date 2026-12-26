import pytest

from smolreader.highlights import (
    NOT_FOUND,
    Range,
    around,
    in_order,
    placed,
    stops,
    whole_letters,
    with_note,
    with_parts,
    with_word,
    without,
)
from smolreader.model import Highlight
from smolreader.prose import plain, to_prose

TEXT = "One two. Three four. Five six."


def cursor_texts(markdown: str) -> list[str]:
    return [
        prose.text[stop.start : stop.end] for prose in to_prose(markdown, "https://a.example") for stop in stops(prose)
    ]


@pytest.mark.parametrize(
    ("markdown", "expected"),
    [
        ("One. Two! Three? Four", ["One.", "Two!", "Three?", "Four"]),
        ("Use e.g. this one. Then stop.", ["Use e.g. this one.", "Then stop."]),
        ("It costs 3.5 dollars. “Really?” Yes.", ["It costs 3.5 dollars.", "“Really?”", "Yes."]),
        ("A **bold. Mark** and a [link. Here](/x) end.", ["A bold.", "Mark and a link.", "Here end."]),
        ("これは本です。次の文です。", ["これは本です。", "次の文です。"]),
        ("It is small.[^1] It is fast.[^note]", ["It is small.[^1]", "It is fast.[^note]"]),
        ("Dr. Smith met J. K. Rowling. The U.S. Army left.", ["Dr. Smith met J. K. Rowling.", "The U.S. Army left."]),
        ("See Fig. 3 and e.g. SQLite. No. 5 is out.", ["See Fig. 3 and e.g. SQLite.", "No. 5 is out."]),
        ("Is it good? No. It is bad.", ["Is it good?", "No.", "It is bad."]),
        ("Wait… What?", ["Wait…", "What?"]),
        ("...", ["..."]),
        ("One.\n\n---\n\nTwo.", ["One.", "Two."]),
        ("- One. Two.\n- Three", ["One.", "Two.", "Three"]),
        ("```\na = 1. \nB = 2\n```", ["a = 1. \nB = 2"]),
        ("| A | B |\n| --- | --- |\n| One. Two. | |\n| | Three |", ["A\nB", "One. Two.", "Three"]),
    ],
)
def test_the_cursor_stops_at_each_sentence(markdown: str, expected: list[str]):
    assert cursor_texts(markdown) == expected


def test_the_cursor_does_not_stop_at_your_own_text():
    assert stops(plain("note", "My note. It is short.")) == []


def test_the_end_of_a_selection_moves_by_word():
    selected = Range(1, 9, 20)
    longer = with_word(TEXT, selected, 1)
    assert TEXT[longer.start : longer.end] == "Three four. Five"
    assert with_word(TEXT, longer, -1) == selected
    shorter = with_word(TEXT, selected, -1)
    assert TEXT[shorter.start : shorter.end] == "Three"
    assert with_word(TEXT, shorter, -1) == shorter
    end = Range(1, 21, 30)
    assert with_word(TEXT, end, 1) == end


def test_a_word_of_japanese_is_one_letter():
    text = "本です。次の文です。"
    longer = with_word(text, Range(1, 0, 4), 1)
    assert text[longer.start : longer.end] == "本です。次"
    assert with_word(text, longer, -1).end == 4


@pytest.mark.parametrize(
    ("text", "part", "whole"),
    [
        ("e\u0301 x", (0, 1), "e\u0301"),
        ("a 👍🏽 b", (2, 3), "👍🏽"),
        ("a 👍🏽 b", (3, 5), "👍🏽 "),
        ("abc", (1, 3), "bc"),
    ],
)
def test_a_letter_is_never_cut(text: str, part: tuple[int, int], whole: str):
    start, end = whole_letters(text, *part)
    assert text[start:end] == whole


def highlight(id: str, start: int, end: int, note: str | None = None, block: int = 1) -> Highlight:
    return Highlight(id, block, start, end, TEXT[start:end], note)


def test_one_highlight_for_each_paragraph():
    first, second = with_parts((), [Range(1, 0, 8), Range(2, 9, 20)], {1: TEXT, 2: TEXT})
    assert (first.block, first.quote, second.block, second.quote) == (1, "One two.", 2, "Three four.")
    assert first.id != second.id


def test_highlights_that_touch_become_one_and_keep_their_notes():
    old = (highlight("b", 21, 25, "second"), highlight("a", 4, 12, "first"), highlight("c", 0, 8, block=2))
    kept, new = with_parts(old, [Range(1, 9, 23)], {1: TEXT})
    assert kept == old[2]
    assert (new.start, new.end, new.quote, new.note) == (4, 25, TEXT[4:25], "first\n\nsecond")
    assert new.id not in {"a", "b", "c"}


def test_a_part_inside_a_highlight_changes_nothing():
    old = (highlight("a", 0, 20, "mine"),)
    assert with_parts(old, [Range(1, 9, 14)], {1: TEXT}) == old
    assert around(old, Range(1, 9, 14)) == old[0]
    assert around(old, Range(1, 9, 25)) is None


def test_two_highlights_side_by_side_stay_two():
    assert len(with_parts((highlight("a", 0, 8),), [Range(1, 8, 20)], {1: TEXT})) == 2


def test_an_empty_note_goes_and_the_highlight_stays():
    old = (highlight("a", 0, 8), highlight("b", 9, 20))
    noted = with_note(old, "b", "Steal this.")
    assert [h.note for h in noted] == [None, "Steal this."]
    assert with_note(noted, "b", " \n") == old
    assert without(old, [old[0]]) == (old[1],)


def where(highlights: tuple[Highlight, ...]) -> list[tuple[str, int, int]]:
    return [(h.id, h.block, h.start) for h in highlights]


def test_a_highlight_goes_with_its_quote_and_keeps_its_id_and_note():
    old = highlight("a", 9, 20, "mine")
    assert placed([old], {1: TEXT}) == (old,)
    assert placed([old], {1: "New.", 2: f"More. {TEXT}"}) == (Highlight("a", 2, 15, 26, old.quote, "mine"),)
    assert placed([old], {1: f"One. {TEXT}"}) == (Highlight("a", 1, 14, 25, old.quote, "mine"),)


@pytest.mark.parametrize(
    ("old", "new"),
    [
        pytest.param(4, 5, id="nearest"),
        pytest.param(3, 1, id="first-of-two-as-near"),
    ],
)
def test_a_quote_that_is_there_more_than_once(old: int, new: int):
    texts = {1: "Yes. Yes.", 2: "No.", 3: "No.", 4: "No.", 5: "Yes."}
    assert where(placed([Highlight("a", old, 0, 4, "Yes.")], texts)) == [("a", new, 0)]


def test_two_highlights_never_get_one_place():
    first, second, third = (Highlight(id, block, 0, 4, "Yes.") for id, block in (("a", 1), ("b", 2), ("c", 3)))
    texts = {1: "No.", 2: "Yes.", 3: "Yes. Yes."}
    assert where(placed([first, second], texts)) == [("a", 3, 0), ("b", 2, 0)]
    assert where(placed([third, second, first], texts)) == [("c", 3, 0), ("b", 2, 0), ("a", 3, 5)]
    lost = placed([first, second, third], {1: "Yes."})
    assert where(lost) == [("a", 1, 0), ("b", NOT_FOUND, 0), ("c", NOT_FOUND, 0)]

    whole, inside = Highlight("a", 4, 0, 12, "Yes. And no."), Highlight("b", 4, 5, 12, "And no.")
    assert where(placed([inside, whole], {1: whole.quote})) == [("b", NOT_FOUND, 5), ("a", 1, 0)]


def test_a_lost_highlight_comes_last_and_can_come_back():
    old = (highlight("a", 9, 20, "mine"), highlight("b", 0, 8, block=2))
    lost = placed(old, {1: "New.", 2: TEXT[:8]})
    assert where(lost) == [("a", NOT_FOUND, 9), ("b", 2, 0)]
    assert [h.id for h in in_order(lost)] == ["b", "a"]
    assert placed(lost, {1: "New.", 2: TEXT[:8]}) == lost
    assert placed(lost, {1: TEXT, 2: TEXT}) == old


def test_a_highlight_with_no_quote_is_not_found():
    assert where(placed([Highlight("a", 7, 0, 3, "")], {1: TEXT})) == [("a", NOT_FOUND, 0)]

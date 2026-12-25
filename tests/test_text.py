from smolreader.text import clean_line, clean_text


def test_removes_terminal_escape_codes():
    assert clean_text("a \x1b[31mred\x1b[0m word") == "a red word"
    assert clean_text("\x1b]0;new window title\x07text") == "text"
    assert clean_text("\x1b]8;;https://x.example\x1b\\link\x1b]8;;\x1b\\") == "link"
    assert clean_text("\x9b2Jtext") == "text"


def test_an_escape_code_with_no_end_does_not_remove_the_text():
    assert clean_text("\x1b]0;title and the rest") == "0;title and the rest"


def test_removes_control_characters_and_direction_marks():
    assert clean_text("a\x00b\x07c\x7fd\u202ee\u2066f") == "abcdef"


def test_keeps_lines_tabs_and_markup():
    assert (
        clean_text("one\r\ntwo\rthree\tfour [red]five[/red] 日本 🫧") == "one\ntwo\nthree\tfour [red]five[/red] 日本 🫧"
    )


def test_clean_line_gives_one_line():
    assert clean_line("  A\n title\t with   space ") == "A title with space"

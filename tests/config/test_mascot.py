import pytest

from smolreader.config import Fields, FormatError, MascotConfig, read_mascot


def test_no_table_and_an_empty_table_give_the_same_smol_as_smolscribe():
    smol = MascotConfig(body="blob", colour="mauve", size="normal", item="none", animate=True)
    assert read_mascot(None) == read_mascot(Fields({}, "config.toml [mascot]")) == smol


def test_reads_every_setting():
    table = {"body": "cat", "colour": "teal", "size": "mini", "item": "crown", "animate": False}
    assert read_mascot(Fields(table, "config.toml [mascot]")) == MascotConfig("cat", "teal", "mini", "crown", False)


@pytest.mark.parametrize(
    ("table", "message"),
    [
        ({"body": "dragon"}, "'body' must be one of blob, cat, octopus, got 'dragon'"),
        ({"item": "monocle"}, "'item' must be one of none, sprout"),
        ({"animate": "no"}, "'animate' must be true or false"),
        ({"recording": True}, "unknown keys: recording"),
        ("cat", "expected a table"),
    ],
)
def test_a_bad_table_says_what_is_wrong(table: object, message: str):
    with pytest.raises(FormatError) as error:
        read_mascot(Fields(table, "config.toml [mascot]"))
    assert str(error.value).startswith("config.toml [mascot]: ") and message in str(error.value)

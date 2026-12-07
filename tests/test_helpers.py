import pytest

import helpers
from models import Language, Length, Section, Source, Summary


def test_word_count_counts_headings_and_bullets_not_title():
    summary = Summary(
        title="A long title that is not counted",
        sections=[
            Section(heading="Light reactions", bullets=["Water is split.", "ATP is made"]),
            Section(heading="Calvin cycle", bullets=["Carbon is fixed."]),
        ],
    )
    assert helpers.word_count(summary) == 2 + 3 + 3 + 2 + 3


@pytest.mark.parametrize(
    "count, length, expected",
    [
        (134, Length.MEDIUM, False),
        (135, Length.MEDIUM, True),
        (440, Length.MEDIUM, True),
        (441, Length.MEDIUM, False),
        (0, Length.SHORT, True),
        (165, Length.SHORT, True),
        (166, Length.SHORT, False),
        (359, Length.LONG, False),
        (360, Length.LONG, True),
        (880, Length.LONG, True),
        (881, Length.LONG, False),
    ],
)
def test_within_word_range(count, length, expected):
    assert helpers.within_word_range(count, length) is expected


def test_range_text():
    assert helpers.range_text(Length.SHORT) == "under 150"
    assert helpers.range_text(Length.MEDIUM) == "150–400"
    assert helpers.range_text(Length.LONG) == "400–800"


def test_input_fingerprint():
    def fp(raw="notes", length=Length.MEDIUM, demo=False):
        return helpers.input_fingerprint(Source.TEXT, raw, length, Language.EN, demo)

    assert fp() == fp()
    assert len(fp()) == 64
    assert fp(length=Length.SHORT) != fp()
    assert fp(raw="other notes") != fp()
    assert fp(raw="a", demo=True) == fp(raw="b", demo=True)
    assert helpers.input_fingerprint(Source.PDF, b"%PDF", Length.MEDIUM, Language.EN, False) != fp(
        raw="%PDF"
    )


def test_fingerprint_changes_with_each_input():
    def fp(source=Source.TEXT, raw="notes", length=Length.MEDIUM, language=Language.EN):
        return helpers.input_fingerprint(source, raw, length, language, False)

    base = fp()
    assert fp() == base
    assert fp(source=Source.PDF, raw=b"") != fp(source=Source.TEXT, raw="")
    assert fp(raw="notes!") != base
    assert fp(length=Length.LONG) != base
    assert fp(language=Language.NO) != base
    assert fp(source=Source.PDF, raw=b"%PDF-1") == fp(source=Source.PDF, raw=b"%PDF-1")
    assert fp(source=Source.PDF, raw=b"%PDF-1") != fp(source=Source.PDF, raw=b"%PDF-2")


def test_fingerprint_demo_flag():
    def fp(source=Source.TEXT, raw="notes", length=Length.MEDIUM, language=Language.EN, demo=True):
        return helpers.input_fingerprint(source, raw, length, language, demo)

    assert fp(demo=True) != fp(demo=False)
    base = fp()
    assert fp(source=Source.PDF, raw=b"%PDF-1") == base
    assert fp(raw="other notes") == base
    assert fp(raw="") == base
    assert fp(length=Length.LONG) == base
    assert fp(language=Language.NO) == base

import pytest

import quiz
from conftest import make_pack
from models import StudyPack


def pack():
    return StudyPack.model_validate(make_pack(correct_index=1))


def test_all_correct():
    results = quiz.check(pack(), [1, 1, 1, 1, 1])
    assert results == [True] * 5
    assert quiz.score(results) == 5


def test_all_wrong():
    results = quiz.check(pack(), [0, 2, 3, 0, 2])
    assert results == [False] * 5
    assert quiz.score(results) == 0


def test_mix():
    results = quiz.check(pack(), [1, 0, 1, 3, 1])
    assert results == [True, False, True, False, True]
    assert quiz.score(results) == 3


@pytest.mark.parametrize(
    "answers, expected",
    [
        ([1, 0, 2, 3, 1], []),
        ([1, None, 2, None, 1], [2, 4]),
        ([None] * 5, [1, 2, 3, 4, 5]),
    ],
    ids=["none", "two-and-four", "all"],
)
def test_missing(answers, expected):
    assert quiz.missing(answers) == expected


@pytest.mark.parametrize(
    "answers",
    [[1, None, 1, 1, 1], [1, 1, 1, 1], [1, 1, 1, 1, 1, 1]],
    ids=["unanswered", "short", "long"],
)
def test_check_rejects_incomplete_answers(answers):
    with pytest.raises(ValueError):
        quiz.check(pack(), answers)

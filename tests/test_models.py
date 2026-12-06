import pytest
from pydantic import ValidationError

from conftest import make_pack
from models import StudyPack


def test_valid_pack_passes():
    pack = StudyPack.model_validate(make_pack())
    assert pack.summary.title == "Photosynthesis"
    assert len(pack.quiz) == 5
    assert pack.quiz[0].correct_index == 1


@pytest.mark.parametrize(
    "kwargs",
    [
        {"options": 3},
        {"correct_index": 4},
        {"questions": 4},
        {"questions": 6},
    ],
)
def test_invalid_pack_is_rejected(kwargs):
    with pytest.raises(ValidationError):
        StudyPack.model_validate(make_pack(**kwargs))

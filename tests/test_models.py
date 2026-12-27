"""Which numbers a song may have.

The expected words are Lithuanian, because users read these messages. In `domain/messages.py` every
message has an English name.
"""

import math
from dataclasses import is_dataclass

import pytest

from timbre.domain import models
from timbre.domain.constants import VECTOR_DIM, VECTOR_SIZES
from timbre.domain.models import Features, Track

VALID_VECTOR = tuple([1.0] + [0.0] * (VECTOR_DIM - 1))


def make(**changes):
    fields = {
        "vector": VALID_VECTOR,
        "bpm": 124.0,
        "key": "8A",
        "key_confidence": 0.81,
        "loudness_lufs": -8.2,
        "moods": {"instrumental": 0.93},
    }
    fields.update(changes)
    return Features(**fields)


@pytest.mark.stage2
def test_correct_features_are_accepted():
    # Act
    features = make()

    # Assert
    assert len(features.vector) == VECTOR_DIM
    assert features.feature_set == "synthetic-v1"


@pytest.mark.stage2
def test_short_vector_is_rejected():
    # Act & Assert
    with pytest.raises(ValueError, match="ilgis"):
        make(vector=(1.0, 0.0))


@pytest.mark.stage2
def test_nan_in_the_vector_is_rejected():
    # Act & Assert
    with pytest.raises(ValueError, match="skaičius"):
        make(vector=(float("nan"), *VALID_VECTOR[1:]))


@pytest.mark.stage2
def test_infinity_in_the_vector_is_rejected():
    # Act & Assert
    with pytest.raises(ValueError, match="skaičius"):
        make(vector=(float("inf"), *VALID_VECTOR[1:]))


@pytest.mark.stage2
@pytest.mark.parametrize("bad_value", [-0.1, 1.5])
def test_key_confidence_outside_0_to_1_is_rejected(bad_value):
    # Act & Assert
    with pytest.raises(ValueError, match="key_confidence"):
        make(key_confidence=bad_value)


@pytest.mark.stage2
def test_key_confidence_of_0_and_1_is_accepted():
    # Act & Assert
    assert make(key_confidence=0.0).key_confidence == 0.0
    assert make(key_confidence=1.0).key_confidence == 1.0


@pytest.mark.stage2
def test_vector_size_is_checked_before_its_values():
    # Act & Assert: the vector is too short and has a NaN, the message is about the length
    with pytest.raises(ValueError, match="ilgis"):
        make(vector=(float("nan"), 1.0))


@pytest.mark.stage2
def test_every_position_of_the_vector_is_checked():
    # Arrange: the bad number is not in the first place
    bad = list(VALID_VECTOR)
    bad[200] = math.inf

    # Act & Assert
    with pytest.raises(ValueError, match="200"):
        make(vector=tuple(bad))


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"bpm": 0.0}, "tempas"),
        ({"bpm": -124.0}, "tempas"),
        ({"bpm": math.nan}, "tempas"),
        ({"bpm": math.inf}, "tempas"),
        ({"bpm": 1000.1}, "tempas"),
        ({"loudness_lufs": math.nan}, "garsumas"),
        ({"loudness_lufs": -math.inf}, "garsumas"),
        ({"moods": {"dark": 1.01}}, "dark"),
        ({"moods": {"dark": -0.1}}, "dark"),
        ({"moods": {"instrumental": 0.5, "dark": math.nan}}, "dark"),
        ({"key_confidence": math.nan}, "key_confidence"),
    ],
)
def test_impossible_number_is_rejected(change, message):
    # Act & Assert: the message says which number is wrong
    with pytest.raises(ValueError, match=message):
        make(**change)


@pytest.mark.parametrize("first", [0.0, 0.99, 1.01, 3.0])
def test_vector_of_another_length_is_rejected(first):
    # Arrange: a model gives vectors of length 1, so another length means that the data is damaged
    vector = (first, *VALID_VECTOR[1:])

    # Act & Assert
    with pytest.raises(ValueError, match="nenormalizuotas"):
        make(vector=vector)


def test_rounded_vector_is_accepted():
    # Arrange: the numbers in the catalog are rounded, so the length is not exactly 1
    vector = (0.9999, *VALID_VECTOR[1:])

    # Act & Assert
    assert make(vector=vector).vector == vector


@pytest.mark.parametrize(
    "change", [{"bpm": 0.1}, {"bpm": 1000.0}, {"moods": {"dark": 0.0}}, {"moods": {"dark": 1.0}}]
)
def test_number_at_the_edge_is_accepted(change):
    # Act & Assert
    make(**change)


@pytest.mark.parametrize("missing", ["song_id", "tenant_id"])
@pytest.mark.parametrize("empty", ["", " "])
def test_song_must_have_an_id_and_an_owner(missing, empty):
    # Arrange
    fields = {"song_id": "s-1", "tenant_id": "t-77", missing: empty}

    # Act & Assert: without an owner nobody would know who may see the song
    with pytest.raises(ValueError, match=f"^nėra lauko {missing}$"):
        Track(**fields, title="Title", artist="Artist", features=make())


def test_vector_size_depends_on_the_model(second_model):
    # Arrange
    three_numbers = (1.0, 0.0, 0.0)

    # Act & Assert: right for one model, wrong for the other
    assert make(vector=three_numbers, feature_set=second_model).vector == three_numbers
    with pytest.raises(ValueError, match="ilgis 3, turi būti 256"):
        make(vector=three_numbers)
    with pytest.raises(ValueError, match="ilgis 256, turi būti 3"):
        make(feature_set=second_model)


def test_vector_of_an_unknown_model_is_rejected(second_model):
    # Arrange: at least two models are known
    known = ", ".join(sorted(VECTOR_SIZES))

    # Act & Assert
    with pytest.raises(ValueError, match=f"'no-such-model'; galimi: {known}$"):
        make(feature_set="no-such-model")


def test_no_field_can_be_replaced():
    # Arrange: every kind of data that modules pass to each other
    kinds = [kind for kind in vars(models).values() if is_dataclass(kind)]

    # Assert
    assert Features in kinds
    assert all(kind.__dataclass_params__.frozen for kind in kinds)


def test_extra_measurements_may_have_any_name_but_must_be_numbers():
    # Act & Assert
    assert make().extra == {}
    assert make(extra={"no such thing yet": -3.5}).extra == {"no such thing yet": -3.5}
    for wrong in (math.nan, math.inf):
        with pytest.raises(ValueError, match="energy"):
            make(extra={"energy": wrong})

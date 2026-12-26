"""Which numbers a song may have."""

import math

import pytest

from timbre.domain.constants import VECTOR_DIM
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
def test_vector_length_is_checked_before_its_values():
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


@pytest.mark.parametrize("missing", ["song_id", "tenant_id"])
@pytest.mark.parametrize("empty", ["", " "])
def test_song_must_have_an_id_and_an_owner(missing, empty):
    # Arrange
    fields = {"song_id": "s-1", "tenant_id": "t-77", missing: empty}

    # Act & Assert: without an owner nobody would know who may see the song
    with pytest.raises(ValueError, match=missing):
        Track(**fields, title="Title", artist="Artist", features=make())

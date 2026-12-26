"""Why a song is in the results, in words."""

import pytest

from tests.conftest import DOCUMENT_WEIGHTS, build_features, build_track
from timbre.domain import messages
from timbre.domain.constants import MOOD_DARK, MOOD_INSTRUMENTAL
from timbre.domain.explain import explain
from timbre.domain.scoring import DEFAULT_STRATEGIES, score_track


def score(query, candidate):
    return score_track(query, candidate, DOCUMENT_WEIGHTS, DEFAULT_STRATEGIES)


@pytest.mark.stage2
def test_unrelated_songs_still_get_two_explanations():
    # Arrange: nothing is similar, neither sound, tempo, key nor mood
    query = build_track("Q", artist="A")
    candidate = build_track(
        "C",
        artist="B",
        features=build_features(
            cosine_to_query=0.05, axis=7, bpm=71.0, key="", moods={"other": 0.1}
        ),
    )

    # Act
    explanations = explain(query, score(query, candidate))

    # Assert
    assert len(explanations) >= 2


@pytest.mark.stage2
def test_more_explanations_are_given_when_asked():
    # Arrange
    query = build_track("Q", artist="A")
    candidate = build_track(
        "C",
        artist="B",
        features=build_features(
            cosine_to_query=0.05, axis=7, bpm=71.0, key="", moods={"other": 0.1}
        ),
    )

    # Act
    explanations = explain(query, score(query, candidate), min_count=5)

    # Assert
    assert len(explanations) >= 5


@pytest.mark.stage2
def test_doubled_tempo_has_its_own_text():
    # Arrange: K4 of the document, 124 and 62 BPM
    query = build_track("Q", artist="A", bpm=124.0)
    candidate = build_track(
        "C", artist="B", features=build_features(cosine_to_query=0.86, axis=4, bpm=62.0)
    )

    # Act
    explanations = explain(query, score(query, candidate))

    # Assert
    assert any("dvigubai" in text for text in explanations)
    assert any("124 ir 62 BPM" in text for text in explanations)


@pytest.mark.stage2
def test_close_tempo_is_not_called_doubled():
    # Arrange: K1 of the document, 124 and 126 BPM
    query = build_track("Q", artist="A", bpm=124.0)
    candidate = build_track(
        "C", artist="B", features=build_features(cosine_to_query=0.91, axis=4, bpm=126.0)
    )

    # Act
    explanations = explain(query, score(query, candidate))

    # Assert
    assert "124 ir 126 BPM" in explanations


@pytest.mark.parametrize(
    ("bpm", "text"), [(124.0, "124"), (123.5, "123,5"), (123.96, "124"), (100.04, "100")]
)
def test_tempo_has_at_most_one_decimal_and_no_useless_zero(bpm, text):
    # Act & Assert
    assert messages.close_tempo(bpm, 126.0) == f"{text} ir 126 BPM"


@pytest.mark.stage2
def test_two_instrumental_songs_are_explained():
    # Arrange
    query = build_track("Q", artist="A", moods={MOOD_INSTRUMENTAL: 0.93, MOOD_DARK: 0.7})
    candidate = build_track(
        "C",
        artist="B",
        features=build_features(
            cosine_to_query=0.9,
            axis=4,
            moods={MOOD_INSTRUMENTAL: 0.88, MOOD_DARK: 0.69},
        ),
    )

    # Act
    explanations = explain(query, score(query, candidate))

    # Assert
    assert "abi instrumentinės" in explanations


@pytest.mark.stage2
def test_keys_that_clash_are_not_called_matching():
    # Arrange: 8A and 3B are 6 steps apart
    query = build_track("Q", artist="A", key="8A", key_confidence=1.0)
    candidate = build_track(
        "C",
        artist="B",
        features=build_features(cosine_to_query=0.9, axis=4, key="3B", key_confidence=1.0),
    )

    # Act
    explanations = explain(query, score(query, candidate))

    # Assert
    assert "tonacijos dera" not in explanations

"""How two songs are scored.

`test_document_example_gives_all_six_scores` proves that the code matches the approved stage I
document. Never change its numbers to make it pass: if it fails, the code is wrong. It uses nothing
from `conftest.py`, so it can be read on its own.
"""

import math
from dataclasses import replace

import pytest

from timbre.domain.constants import MOOD_DARK, MOOD_INSTRUMENTAL, VECTOR_DIM
from timbre.domain.errors import ErrorCode, TimbreError
from timbre.domain.models import Features, Track
from timbre.domain.scoring import (
    DEFAULT_CRITERIA,
    DEFAULT_STRATEGIES,
    KeyCriterion,
    MoodCriterion,
    TempoCriterion,
    VectorCriterion,
    cosine,
    score_all,
    score_track,
    validate_weights,
)

# Copied from the document, not from the code: the test compares the code with the document.
DOCUMENT_WEIGHTS = {
    "vector": 0.70,
    "tempo": 0.10,
    "key": 0.05,
    "loudness": 0.05,
    "mood": 0.10,
}

# The query points along the first axis. Another song gets the cosine it needs on that axis and the
# rest of its length on the second one.
QUERY_VECTOR = tuple([1.0] + [0.0] * (VECTOR_DIM - 1))


def unit_vector_with_cosine(target: float) -> tuple[float, ...]:
    """Return a vector of length 1 whose cosine with QUERY_VECTOR is `target`."""
    values = [0.0] * VECTOR_DIM
    values[0] = target
    values[1] = math.sqrt(1.0 - target * target)
    return tuple(values)


def make_features(
    *,
    cosine_to_query: float = 1.0,
    bpm: float = 124.0,
    key: str = "8A",
    key_confidence: float = 0.81,
    loudness_lufs: float = -8.2,
    moods: dict[str, float] | None = None,
) -> Features:
    """The features of the document's query, except the ones that are given."""
    return Features(
        vector=unit_vector_with_cosine(cosine_to_query),
        bpm=bpm,
        key=key,
        key_confidence=key_confidence,
        loudness_lufs=loudness_lufs,
        moods={MOOD_INSTRUMENTAL: 0.93, MOOD_DARK: 0.71} if moods is None else moods,
    )


def make_track(
    song_id: str,
    title: str,
    artist: str,
    features: Features,
    tenant_id: str = "t-77",
) -> Track:
    return Track(
        song_id=song_id,
        tenant_id=tenant_id,
        title=title,
        artist=artist,
        features=features,
    )


def document_query() -> Track:
    """The query of the document: 124 BPM, 8A (0.81), -8.2 LUFS, artist A-1021."""
    return make_track("Q", "Query", "A-1021", make_features())


def document_candidates() -> list[Track]:
    """The six candidates of the document."""
    rows = [
        # id, title, artist, cosine, bpm, key, key confidence, loudness, instrumental, dark
        ("K1", "Nightfield", "Kepler Grove", 0.91, 126.0, "8A", 0.88, -7.5, 0.88, 0.69),
        ("K2", "Nightfield (Remix)", "Kepler Grove", 0.90, 126.0, "8A", 0.86, -7.4, 0.87, 0.70),
        ("K3", "Drift Layer", "Kepler Grove", 0.89, 122.0, "9A", 0.77, -8.8, 0.90, 0.66),
        ("K4", "Slow Tide", "Mara Vale", 0.86, 62.0, "8A", 0.75, -9.0, 0.95, 0.60),
        ("K5", "Copper Dust", "Juno Reef", 0.88, 138.0, "3B", 0.60, -6.0, 0.40, 0.80),
        ("K6", "Inner Field", "A-1021", 0.94, 124.0, "8A", 0.80, -8.0, 0.92, 0.72),
    ]
    return [
        make_track(
            song_id,
            title,
            artist,
            make_features(
                cosine_to_query=cosine_to_query,
                bpm=bpm,
                key=key,
                key_confidence=key_confidence,
                loudness_lufs=loudness_lufs,
                moods={MOOD_INSTRUMENTAL: instrumental, MOOD_DARK: dark},
            ),
        )
        for (
            song_id,
            title,
            artist,
            cosine_to_query,
            bpm,
            key,
            key_confidence,
            loudness_lufs,
            instrumental,
            dark,
        ) in rows
    ]


@pytest.mark.stage2
def test_document_example_gives_all_six_scores():
    # Arrange
    query = document_query()
    candidates = document_candidates()
    expected = {
        "K1": 0.908,
        "K2": 0.900,
        "K3": 0.883,
        "K4": 0.877,
        "K5": 0.720,
        "K6": 0.945,
    }

    # Act
    scored = score_all(query, candidates, DOCUMENT_WEIGHTS, DEFAULT_STRATEGIES)

    # Assert
    actual = {item.track.song_id: item.total_score for item in scored}
    assert actual == pytest.approx(expected, abs=0.001)


@pytest.mark.stage2
def test_half_tempo_counts_as_the_same_tempo():
    # Arrange
    query = make_features(bpm=124.0)
    candidate = make_features(bpm=62.0)

    # Act
    score = TempoCriterion().score(query, candidate)

    # Assert
    assert score == pytest.approx(1.0, abs=0.001)


def test_double_tempo_counts_as_the_same_tempo_from_either_side():
    # Arrange
    slow, fast = make_features(bpm=62.0), make_features(bpm=126.0)

    # Act
    scores = [TempoCriterion().score(slow, fast), TempoCriterion().score(fast, slow)]

    # Assert: twice 62 is 124, so 2 BPM are missing, and e^(-(2/6)^2) = 0.895
    assert scores == pytest.approx([0.895, 0.895], abs=0.001)


@pytest.mark.stage2
def test_tempo_difference_of_14_bpm_scores_almost_zero():
    # Arrange
    query = make_features(bpm=124.0)
    candidate = make_features(bpm=138.0)

    # Act
    score = TempoCriterion().score(query, candidate)

    # Assert
    assert score == pytest.approx(0.0043, abs=0.0001)


@pytest.mark.stage2
def test_key_score_is_lowered_by_the_smaller_confidence():
    # Arrange
    query = make_features(key="8A", key_confidence=0.81)
    candidate = make_features(key="8A", key_confidence=0.88)

    # Act
    score = KeyCriterion().score(query, candidate)

    # Assert
    assert score == pytest.approx(0.81, abs=0.001)


@pytest.mark.stage2
def test_keys_8a_and_3b_score_zero():
    # Arrange
    query = make_features(key="8A", key_confidence=1.0)
    candidate = make_features(key="3B", key_confidence=1.0)

    # Act
    score = KeyCriterion().score(query, candidate)

    # Assert
    assert score == 0.0


@pytest.mark.stage2
def test_unknown_key_scores_zero():
    # Arrange
    query = make_features(key="", key_confidence=1.0)
    candidate = make_features(key="8A", key_confidence=1.0)

    # Act
    score = KeyCriterion().score(query, candidate)

    # Assert
    assert score == 0.0


@pytest.mark.stage2
def test_mood_score_without_common_moods_is_zero():
    # Arrange
    query = make_features(moods={MOOD_INSTRUMENTAL: 0.93})
    candidate = make_features(moods={"energetic": 0.93})

    # Act
    score = MoodCriterion().score(query, candidate)

    # Assert
    assert score == 0.0


@pytest.mark.stage2
def test_weight_outside_0_to_1_is_an_invalid_weight():
    # Arrange
    too_low = {"vector": -0.1, "tempo": 0.5}
    too_high = {"vector": 1.5, "tempo": 0.5}

    # Act & Assert
    for weights in (too_low, too_high):
        with pytest.raises(TimbreError) as info:
            validate_weights(weights, DEFAULT_STRATEGIES)
        assert info.value.code is ErrorCode.INVALID_WEIGHT


@pytest.mark.stage2
def test_unknown_criterion_name_is_an_invalid_weight():
    # Arrange
    weights = {"foo": 1.0}

    # Act & Assert
    with pytest.raises(TimbreError) as info:
        validate_weights(weights, DEFAULT_STRATEGIES)
    assert info.value.code is ErrorCode.INVALID_WEIGHT


def test_wrong_name_of_a_criterion_is_answered_with_the_right_ones():
    # Arrange
    strategies = {"tempo": TempoCriterion(), "key": KeyCriterion()}

    # Act & Assert
    with pytest.raises(TimbreError, match=r"'foo'; galimi: key, tempo$"):
        validate_weights({"foo": 1.0}, strategies)


def test_scoring_checks_the_weights_itself():
    # Arrange: without the check this would be a division by zero
    track = make_track("Q", "Query", "A", make_features())

    # Act & Assert
    with pytest.raises(TimbreError) as info:
        score_all(track, [track], {"tempo": 0.0}, DEFAULT_STRATEGIES)
    assert info.value.code is ErrorCode.ZERO_WEIGHTS


@pytest.mark.stage2
def test_weights_that_sum_to_zero_are_rejected():
    # Arrange
    weights = {"vector": 0.0, "tempo": 0.0, "key": 0.0, "loudness": 0.0, "mood": 0.0}

    # Act & Assert
    with pytest.raises(TimbreError) as info:
        validate_weights(weights, DEFAULT_STRATEGIES)
    assert info.value.code is ErrorCode.ZERO_WEIGHTS


@pytest.mark.stage2
def test_every_criterion_scores_from_0_to_1():
    # Arrange: a negative cosine, half tempo, unknown key, zero confidence, different moods
    pairs = [
        (make_features(), make_features(cosine_to_query=1.0)),
        (make_features(), make_features(cosine_to_query=0.0, bpm=180.0, key="1A")),
        (
            make_features(key="", key_confidence=0.0),
            make_features(cosine_to_query=-0.5, bpm=60.0, key="12B", loudness_lufs=-14.0),
        ),
        (
            make_features(moods={MOOD_DARK: 1.0}),
            make_features(cosine_to_query=0.5, moods={MOOD_INSTRUMENTAL: 0.0}),
        ),
        (
            make_features(key_confidence=1.0, loudness_lufs=-5.0),
            make_features(cosine_to_query=0.33, bpm=61.0, key="7B", key_confidence=1.0),
        ),
    ]

    # Act & Assert
    for query, candidate in pairs:
        for name, strategy in DEFAULT_STRATEGIES.items():
            score = strategy.score(query, candidate)
            assert 0.0 <= score <= 1.0, f"{name} = {score}"


@pytest.mark.parametrize(
    ("first", "second", "expected"),
    [
        ((3.0, 4.0), (6.0, 8.0), 1.0),  # the same direction, another length
        ((3.0, 4.0), (-3.0, -4.0), -1.0),
        ((3.0, 4.0), (4.0, -3.0), 0.0),
        ((3.0, 4.0), (4.0, 3.0), 0.96),  # 24 / (5 * 5)
        ((0.0, 0.0), (3.0, 4.0), 0.0),
        ((3.0, 4.0), (0.0, 0.0), 0.0),
    ],
)
def test_cosine_compares_only_the_direction(first, second, expected):
    # Act & Assert
    assert cosine(first, second) == pytest.approx(expected)


def test_vectors_of_different_lengths_have_no_cosine():
    # Act & Assert: otherwise the end of the longer one would be left out silently
    with pytest.raises(ValueError, match="shorter"):
        cosine((1.0, 0.0), (1.0,))


def test_vector_score_does_not_exceed_1_because_of_rounding():
    # Arrange: this vector has length 1, but its cosine with itself comes out as 1.0000000000000002
    vector = (1 / math.sqrt(3),) * 3 + (0.0,) * (VECTOR_DIM - 3)
    features = replace(make_features(), vector=vector)

    # Act
    score = VectorCriterion().score(features, features)

    # Assert
    assert cosine(vector, vector) > 1.0
    assert score == 1.0


@pytest.mark.stage2
def test_total_is_divided_by_the_sum_of_weights():
    # Arrange: the weights sum to 2. If they summed to 1, the division would change nothing.
    query = make_features(bpm=124.0, key="8A", key_confidence=1.0)
    candidate = make_features(cosine_to_query=1.0, bpm=124.0, key="8A", key_confidence=1.0)
    query_track = make_track("Q", "Query", "A", query)
    candidate_track = make_track("C", "Candidate", "B", candidate)

    # Act
    scored = score_track(
        query_track, candidate_track, {"tempo": 1.0, "key": 1.0}, DEFAULT_STRATEGIES
    )

    # Assert
    assert scored.total_score == pytest.approx(1.0, abs=0.001)


def test_no_two_criteria_share_a_name():
    # Arrange: a class copied from another one, with the name forgotten, would replace the first
    names = [criterion.name for criterion, _ in DEFAULT_CRITERIA]

    # Assert
    assert len(names) == len(set(names))


def test_new_criterion_needs_no_change_to_the_rest_of_the_program():
    # Arrange: a sixth criterion and a measurement that exist only in this test
    class EnergyCriterion:
        name = "energy"

        def score(self, query: Features, candidate: Features) -> float:
            return 1.0 - abs(query.extra["energy"] - candidate.extra["energy"])

    query = make_track("Q", "Query", "A", replace(make_features(), extra={"energy": 0.9}))
    candidate = make_track("C", "Candidate", "B", replace(make_features(), extra={"energy": 0.5}))

    # Act
    scored = score_track(
        query,
        candidate,
        {"tempo": 1.0, "energy": 1.0},
        {**DEFAULT_STRATEGIES, "energy": EnergyCriterion()},
    )

    # Assert: the tempo gives 1, the new criterion 0.6
    assert scored.criterion_scores["energy"] == pytest.approx(0.6)
    assert scored.total_score == pytest.approx(0.8)


@pytest.mark.stage2
def test_different_key_letter_adds_one_step():
    # Arrange
    query = make_features(key="8A", key_confidence=1.0)
    candidate = make_features(key="8B", key_confidence=1.0)

    # Act
    score = KeyCriterion().score(query, candidate)

    # Assert: max(0, 1 - 1/4)
    assert score == pytest.approx(0.75, abs=0.001)


@pytest.mark.stage2
def test_camelot_wheel_wraps_around_after_12():
    # Arrange
    query = make_features(key="1A", key_confidence=1.0)
    candidate = make_features(key="12A", key_confidence=1.0)

    # Act
    score = KeyCriterion().score(query, candidate)

    # Assert: 1 step, not 11
    assert score == pytest.approx(0.75, abs=0.001)


@pytest.mark.stage2
def test_mood_average_uses_only_common_moods():
    # Arrange: one common mood with equal values, one different mood on each side
    query = make_features(moods={MOOD_INSTRUMENTAL: 0.9, MOOD_DARK: 0.1})
    candidate = make_features(moods={MOOD_INSTRUMENTAL: 0.9, "energetic": 0.9})

    # Act
    score = MoodCriterion().score(query, candidate)

    # Assert
    assert score == pytest.approx(1.0, abs=0.001)

"""Why a song is in the results, in words."""

import pytest

from tests.conftest import DOCUMENT_WEIGHTS, build_features, build_track
from timbre.domain import messages
from timbre.domain.constants import MOOD_DARK, MOOD_INSTRUMENTAL
from timbre.domain.explain import explain
from timbre.domain.models import ScoredTrack
from timbre.domain.scoring import DEFAULT_STRATEGIES, score_track


def score(query, candidate):
    return score_track(query, candidate, DOCUMENT_WEIGHTS, DEFAULT_STRATEGIES)


@pytest.mark.stage2
def test_unrelated_songs_still_get_two_explanations():
    # Arrange: sound, tempo, key and mood are not similar, only the loudness is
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


def reasons(scores, *, query_mood=0.1, candidate_mood=0.1, min_count=0, **query_features):
    """Explain a song that was given these scores. By default neither song is instrumental."""
    query = build_track("Q", moods={MOOD_INSTRUMENTAL: query_mood}, **query_features)
    candidate = build_track("C", moods={MOOD_INSTRUMENTAL: candidate_mood})
    return explain(query, ScoredTrack(candidate, 0.5, scores), min_count)


@pytest.mark.parametrize(
    ("criterion", "enough", "reason"),
    [
        ("tempo", 0.80, "124 ir 124 BPM"),
        ("mood", 0.90, "panaši nuotaika"),
        ("key", 0.60, "tonacijos dera"),
        ("loudness", 0.85, "panašus garsumas"),
        ("vector", 0.85, "labai panašus skambėjimas"),
    ],
)
def test_criterion_is_a_reason_from_its_own_score_on(criterion, enough, reason):
    # Act & Assert
    assert reasons({criterion: enough}) == [reason]
    assert reasons({criterion: enough - 0.01}) == []


def test_reasons_go_from_the_strongest_one():
    # Act
    found = reasons({"tempo": 0.81, "key": 0.6, "loudness": 0.9, "vector": 0.99, "mood": 0.95})

    # Assert
    assert found == [
        "labai panašus skambėjimas",
        "panaši nuotaika",
        "panašus garsumas",
        "124 ir 124 BPM",
        "tonacijos dera",
    ]


@pytest.mark.parametrize(
    ("query_mood", "candidate_mood", "expected"),
    [
        (0.5, 0.5, ["abi instrumentinės"]),
        (0.49, 0.5, ["panaši nuotaika"]),
        (0.5, 0.49, ["panaši nuotaika"]),
    ],
)
def test_both_songs_must_be_instrumental_to_say_so(query_mood, candidate_mood, expected):
    # Act & Assert
    found = reasons({"mood": 0.99}, query_mood=query_mood, candidate_mood=candidate_mood)
    assert found == expected


def test_song_without_mood_data_is_not_called_instrumental():
    # Arrange
    known = build_track("K", moods={MOOD_INSTRUMENTAL: 0.9})
    unknown = build_track("U", moods={})

    # Act & Assert
    assert explain(known, ScoredTrack(unknown, 0.5, {}), min_count=0) == []
    assert explain(unknown, ScoredTrack(known, 0.5, {}), min_count=0) == []


@pytest.mark.parametrize(
    ("query_bpm", "expected"),
    [
        (62.0, "62 ir 124 BPM - tas pats tempas dvigubai"),
        (248.0, "248 ir 124 BPM - tas pats tempas dvigubai"),
        (125.0, "125 ir 124 BPM"),
    ],
)
def test_either_tempo_can_be_the_double_one(query_bpm, expected):
    # Act & Assert
    assert reasons({"tempo": 0.9}, bpm=query_bpm) == [expected]


def test_scores_fill_the_gap_when_there_are_too_few_reasons():
    # Arrange: one real reason, and a criterion that has no Lithuanian name yet
    scores = {"tempo": 0.1, "loudness": 0.9, "energy": 0.456}

    # Act & Assert: the total comes first, then the criteria from the closest one
    assert reasons({"tempo": 0.1}, min_count=2) == ["bendras balas 0,50", "tempo sutapimas 0,10"]
    assert reasons(scores, min_count=1) == ["panašus garsumas"]
    assert reasons(scores, min_count=2) == ["panašus garsumas", "bendras balas 0,50"]
    assert reasons(scores, min_count=5) == [
        "panašus garsumas",
        "bendras balas 0,50",
        "garsumo artumas 0,90",
        "energy 0,46",
        "tempo sutapimas 0,10",
    ]

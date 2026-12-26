"""Duplicates, artist limit and diversity: rules 5, 6 and 7 of the stage I document."""

import pytest

from timbre.domain.selection import (
    apply_artist_limit,
    normalize_title,
    remove_duplicates,
    select_diverse,
)


@pytest.mark.stage2
def test_remix_is_a_duplicate_by_title(scored_factory):
    # Arrange
    scored = [
        scored_factory("K1", 0.908, title="Nightfield", artist="Kepler Grove"),
        scored_factory("K2", 0.900, title="Nightfield (Remix)", artist="Kepler Grove"),
    ]

    # Act
    kept, _removed = remove_duplicates(scored, {})

    # Assert
    assert [item.track.song_id for item in kept] == ["K1"]


@pytest.mark.stage2
def test_cosine_above_098_is_a_duplicate(scored_factory):
    # Arrange: only the vectors match, the titles do not
    scored = [
        scored_factory("A", 0.90, title="Nightfield"),
        scored_factory("B", 0.88, title="A Different Title"),
    ]
    pairwise = {("A", "B"): 0.99}

    # Act
    kept, _removed = remove_duplicates(scored, pairwise)

    # Assert
    assert [item.track.song_id for item in kept] == ["A"]


@pytest.mark.stage2
def test_similar_title_is_not_a_duplicate(scored_factory):
    # Arrange: the space matters, and the cosine is below the limit
    scored = [
        scored_factory("A", 0.90, title="Nightfield"),
        scored_factory("B", 0.88, title="Night Field"),
    ]
    pairwise = {("A", "B"): 0.95}

    # Act
    kept, _removed = remove_duplicates(scored, pairwise)

    # Assert
    assert [item.track.song_id for item in kept] == ["A", "B"]


@pytest.mark.stage2
@pytest.mark.parametrize(
    "raw, expected",
    [
        ("Nightfield (Remix)", "nightfield"),
        ("Nightfield - Radio Edit", "nightfield"),
        ("Nightfield feat. Mara Vale", "nightfield"),
        ("Nightfield [Live]", "nightfield"),
        ("Night Field", "night field"),
    ],
)
def test_normalize_title_removes_brackets_and_version_words(raw, expected):
    # Act & Assert
    assert normalize_title(raw) == expected


@pytest.mark.stage2
def test_songs_by_the_query_artist_are_always_removed(document_scored):
    # Arrange: K6 is by the query's artist and has the best score of all
    assert document_scored[0].track.song_id == "K6"

    # Act
    kept, _removed = apply_artist_limit(document_scored, "A-1021", per_artist=1)

    # Assert
    assert "K6" not in [item.track.song_id for item in kept]


@pytest.mark.stage2
def test_artist_limit_keeps_the_best_song(document_scored):
    # Arrange: K1 (0.908) and K3 (0.883) are both by Kepler Grove

    # Act
    kept, _removed = apply_artist_limit(document_scored, "A-1021", per_artist=1)

    # Assert
    kepler = [item.track.song_id for item in kept if item.track.artist == "Kepler Grove"]
    assert kepler == ["K1"]


@pytest.mark.stage2
def test_diversity_gives_the_order_k1_k5_k4(document_scored, document_pairwise):
    # Arrange: what is left after duplicates and the artist limit
    survivors = [item for item in document_scored if item.track.song_id in ("K1", "K4", "K5")]

    # Act
    selected = select_diverse(survivors, document_pairwise, limit=3)

    # Assert: K5 overtakes K4 with a lower score, because K4 is too similar to K1
    assert [item.track.song_id for item in selected] == ["K1", "K5", "K4"]


@pytest.mark.stage2
def test_diversity_without_similarities_sorts_by_score(scored_factory):
    # Arrange
    scored = [
        scored_factory("A", 0.90),
        scored_factory("B", 0.80),
        scored_factory("C", 0.70),
    ]

    # Act
    selected = select_diverse(scored, {}, limit=3)

    # Assert
    assert [item.track.song_id for item in selected] == ["A", "B", "C"]


@pytest.mark.stage2
def test_cosine_of_exactly_098_is_not_a_duplicate(scored_factory):
    # Arrange
    scored = [
        scored_factory("A", 0.90, title="First"),
        scored_factory("B", 0.88, title="Second"),
    ]

    # Act
    kept, removed = remove_duplicates(scored, {("A", "B"): 0.98})

    # Assert
    assert [item.track.song_id for item in kept] == ["A", "B"]
    assert removed == 0


@pytest.mark.stage2
def test_empty_normalized_titles_are_not_duplicates(scored_factory):
    # Arrange: all three titles become ""
    scored = [
        scored_factory("A", 0.90, title="Live", artist="First"),
        scored_factory("B", 0.88, title="Remix", artist="Second"),
        scored_factory("C", 0.86, title="(Live)", artist="Third"),
    ]

    # Act
    kept, removed = remove_duplicates(scored, {})

    # Assert
    assert [item.track.song_id for item in kept] == ["A", "B", "C"]
    assert removed == 0

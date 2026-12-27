"""Duplicates, artist limit and diversity: rules 5, 6 and 7 of the stage I document."""

import unicodedata

import pytest

from timbre.domain.selection import (
    apply_artist_limit,
    main_artist,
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


@pytest.mark.parametrize("version", ["Live", "Remix", "Remaster", "Remastered", "Radio Edit"])
def test_every_version_word_is_cut_even_without_brackets(version):
    # Act & Assert: but only as a whole word
    assert normalize_title(f"Nightfield {version}") == "nightfield"
    assert normalize_title(f"Nightfield {version}s") != "nightfield"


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
    # Arrange: K1 (0.908), K2 (0.900) and K3 (0.883) are by Kepler Grove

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


def test_diversity_looks_at_the_closest_of_the_chosen_songs(scored_factory):
    # Arrange: C is almost like A and not like B, D is a little like both. By the average or the sum
    # of the two similarities C would come first.
    scored = [
        scored_factory("A", 0.90),
        scored_factory("B", 0.89),
        scored_factory("C", 0.80),
        scored_factory("D", 0.65),
    ]
    pairwise = {("A", "C"): 0.9, ("B", "C"): 0.0, ("A", "D"): 0.3, ("B", "D"): 0.3}

    # Act
    selected = select_diverse(scored, pairwise, limit=4)

    # Assert: C gets 0.7 * 0.80 - 0.3 * 0.9 = 0.29, D gets 0.7 * 0.65 - 0.3 * 0.3 = 0.365
    assert [item.track.song_id for item in selected] == ["A", "B", "D", "C"]


def test_song_without_a_known_similarity_has_no_penalty(scored_factory):
    # Arrange: nothing says how alike A and C are
    scored = [scored_factory("A", 0.90), scored_factory("B", 0.80), scored_factory("C", 0.75)]

    # Act
    selected = select_diverse(scored, {("A", "B"): 0.5}, limit=3)

    # Assert: B gets 0.7 * 0.80 - 0.3 * 0.5 = 0.41, C gets 0.7 * 0.75 = 0.525
    assert [item.track.song_id for item in selected] == ["A", "C", "B"]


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


def test_empty_titles_by_one_artist_are_not_duplicates_either(scored_factory):
    # Arrange: both titles become "", so nobody knows whether they are one song
    scored = [
        scored_factory("A", 0.90, title="Live", artist="One"),
        scored_factory("B", 0.88, title="(Live)", artist="One"),
    ]

    # Act
    kept, removed = remove_duplicates(scored, {})

    # Assert
    assert [item.track.song_id for item in kept] == ["A", "B"]
    assert removed == 0


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        # A guest is cut with or without a dot and a space
        ("Shortie ft Maryou", "shortie"),
        ("Song feat.Mara", "song"),
        ("Song Ft. Mara", "song"),
        ("Song featuring Mara feat. Juno", "song"),
        ("Song feat. Feather", "song"),
        ("Summer 91 feat. Mara", "summer 91"),
        # After a number "ft" means feet, and a title can begin with it
        ("6 ft Under", "6 ft under"),
        ("6  ft  Under", "6 ft under"),
        ("Ft. Worth Blues", "ft worth blues"),
        ("Ft. Worth Blues ft. Mara", "ft worth blues"),
        # Nothing is left of the title itself
        ("(Intro) feat. Mara", ""),
        # Not a marker, only a part of a word
        ("Defeat Me", "defeat me"),
        ("Feather", "feather"),
    ],
)
def test_guest_is_cut_from_a_title(raw, expected):
    # Act & Assert
    assert normalize_title(raw) == expected


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("Adele feat. Mara", "adele"),
        ("Adele (ft Mara)", "adele"),
        ("  ADELE ", "adele"),
        # A name can end with the marker
        ("Little Feat", "little feat"),
        ("Little Feat feat. Mara", "little feat"),
        ("Little Feat ft. Mara", "little feat"),
        # A name can have no letters at all
        ("!!!", "!!!"),
        ("", ""),
    ],
)
def test_main_artist_has_no_guests(raw, expected):
    # Act & Assert
    assert main_artist(raw) == expected


def test_unicode_form_of_a_letter_does_not_matter():
    # Arrange: one character, or a plain letter and a separate mark above it
    one, two = unicodedata.normalize("NFC", "Žiema"), unicodedata.normalize("NFD", "Žiema")
    assert one != two

    # Act & Assert
    assert normalize_title(one) == normalize_title(two) == "žiema"
    assert main_artist(one) == main_artist(two) == "žiema"


@pytest.mark.parametrize(
    ("first", "second"),
    [
        (("Home", "Michael"), ("Home", "Edward")),
        # "live" is cut as a version word, so both titles become "forever"
        (("Live Forever", "Oasis"), ("Forever", "Chris")),
        # Nobody knows whether two unknown artists are the same one
        (("Home", ""), ("Home", "")),
    ],
)
def test_same_title_by_another_artist_is_not_a_duplicate(scored_factory, first, second):
    # Arrange
    scored = [
        scored_factory("A", 0.90, title=first[0], artist=first[1]),
        scored_factory("B", 0.88, title=second[0], artist=second[1]),
    ]

    # Act
    kept, removed = remove_duplicates(scored, {})

    # Assert
    assert [item.track.song_id for item in kept] == ["A", "B"]
    assert removed == 0


def test_same_title_with_a_guest_artist_is_a_duplicate(scored_factory):
    # Arrange
    scored = [
        scored_factory("A", 0.90, title="Home", artist="Adele"),
        scored_factory("B", 0.88, title="Home (Remix)", artist="Adele feat. Mara"),
    ]

    # Act
    kept, removed = remove_duplicates(scored, {})

    # Assert
    assert [item.track.song_id for item in kept] == ["A"]
    assert removed == 1


def test_artist_with_a_guest_is_the_same_artist(scored_factory):
    # Arrange
    scored = [
        scored_factory("A", 0.90, artist="Adele feat. Mara"),
        scored_factory("B", 0.88, artist="Adele"),
        scored_factory("C", 0.86, artist="Query Artist ft. Juno"),
    ]

    # Act
    kept, removed = apply_artist_limit(scored, "query artist", per_artist=1)

    # Assert
    assert [item.track.song_id for item in kept] == ["A"]
    assert removed == 2


@pytest.mark.parametrize("query_artist", ["", "Somebody"])
def test_unknown_artists_are_not_one_artist(scored_factory, query_artist):
    # Arrange
    scored = [scored_factory("A", 0.90, artist=""), scored_factory("B", 0.88, artist=" ")]

    # Act
    kept, removed = apply_artist_limit(scored, query_artist, per_artist=1)

    # Assert
    assert [item.track.song_id for item in kept] == ["A", "B"]
    assert removed == 0

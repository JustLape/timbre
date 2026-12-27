"""Rules that must hold for any songs, not only for the ones in examples.

Hypothesis invents the songs. If it finds some that break a rule, it shows the simplest of them.
"""

from collections import Counter

from hypothesis import given, settings
from hypothesis import strategies as st

from tests.conftest import build_features, build_track
from timbre.adapters.in_memory import InMemoryCatalog
from timbre.app.search_service import SearchService
from timbre.domain.constants import MOOD_DARK, MOOD_INSTRUMENTAL, SHARED_CATALOG
from timbre.domain.models import FilterSpec
from timbre.domain.scoring import DEFAULT_STRATEGIES, cosine, score_track
from timbre.domain.selection import main_artist, normalize_title

# The same songs are tried on every run, so a test cannot fail only sometimes.
settings.register_profile("repeatable", derandomize=True, deadline=None, max_examples=60)
settings.load_profile("repeatable")

part = st.floats(0.0, 1.0)
any_features = st.builds(
    build_features,
    cosine_to_query=st.floats(-1.0, 1.0),
    axis=st.integers(1, 5),
    bpm=st.floats(1.0, 1000.0),
    key=st.sampled_from(["8A", "9A", "2B", ""]),
    key_confidence=part,
    loudness_lufs=st.floats(-100.0, 100.0),
    moods=st.fixed_dictionaries({}, optional={MOOD_INSTRUMENTAL: part, MOOD_DARK: part}),
)

# In a catalog the values are few, so that they repeat: the rules are about songs that are alike.
song_rows = st.tuples(
    st.sampled_from(["Home", "Home (Live)", "Forever", "Forever feat. Mara", "Live"]),
    st.sampled_from(["Me", "ME feat. One", "One", "One ft. Two", "Two", "Three", ""]),
    st.sampled_from([SHARED_CATALOG] * 4 + ["t-77", "t-88"]),
    st.builds(
        build_features,
        cosine_to_query=st.sampled_from([0.99, 0.9, 0.6, 0.3]),
        axis=st.integers(1, 4),
        bpm=st.sampled_from([62.0, 100.0, 124.0]),
        key=st.sampled_from(["8A", "2B"]),
        moods=st.sampled_from([{MOOD_INSTRUMENTAL: 0.9}, {MOOD_INSTRUMENTAL: 0.2}]),
    ),
)


def build_catalog(rows):
    """The query comes first: a song by "Me" that t-77 uploaded."""
    tracks = [build_track("Q", title="Query", artist="Me", tenant_id="t-77")]
    for number, (title, artist, tenant_id, features) in enumerate(rows):
        tracks.append(
            build_track(
                f"s-{number:02}",
                title=title,
                artist=artist,
                tenant_id=tenant_id,
                features=features,
            )
        )
    return tracks


catalogs = st.lists(song_rows, min_size=10, max_size=14).map(build_catalog)


def search(tracks, **options):
    options = {"filters": FilterSpec(), **options}
    return SearchService(InMemoryCatalog(tracks)).search(tenant_id="t-77", song_id="Q", **options)


@given(
    any_features, any_features, st.dictionaries(st.sampled_from(sorted(DEFAULT_STRATEGIES)), part)
)
def test_every_score_is_from_0_to_1(first, second, weights):
    # Arrange: at least one weight must not be 0
    weights = {**weights, "vector": max(weights.get("vector", 0.0), 0.01)}
    query, candidate = build_track("a", features=first), build_track("b", features=second)

    # Act
    scored = score_track(query, candidate, weights, DEFAULT_STRATEGIES)

    # Assert: the total may miss 1 by a rounding error
    assert all(0.0 <= score <= 1.0 for score in scored.criterion_scores.values())
    assert 0.0 <= scored.total_score <= 1.0 + 1e-12


@given(catalogs, st.integers(1, 6), st.integers(1, 3))
def test_results_keep_every_rule_of_selection(tracks, limit, artist_limit):
    # Act
    result = search(tracks, limit=limit, artist_limit=artist_limit)
    found = [item.track for item in result.items]

    # Assert: whose songs and how many
    assert all(track.tenant_id == SHARED_CATALOG for track in found)
    assert len(found) <= limit
    assert result.is_partial == (len(found) < limit)

    # Assert: no song twice, neither by its name nor by its sound. The query counts too.
    works = [(normalize_title(track.title), main_artist(track.artist)) for track in found]
    known = [work for work in works if all(work)]
    assert len(known) == len(set(known))
    vectors = [track.features.vector for track in [tracks[0], *found]]
    for number, vector in enumerate(vectors):
        assert all(cosine(vector, earlier) <= 0.98 for earlier in vectors[:number])

    # Assert: nothing by the query's artist and only so many by any other
    per_artist = Counter(artist for _, artist in works if artist)
    assert "me" not in per_artist
    assert all(count <= artist_limit for count in per_artist.values())

    # Assert: the best song is first, and every song has reasons
    assert all(item.total_score <= result.items[0].total_score for item in result.items)
    assert all(len(item.explanations) >= 2 for item in result.items)


@given(
    catalogs,
    st.sampled_from([None, 100.0]),
    st.sampled_from([None, 100.0]),
    st.booleans(),
    st.sampled_from([None, "8A"]),
)
def test_results_pass_every_filter(tracks, bpm_min, bpm_max, instrumental_only, key):
    # Act
    filters = FilterSpec(bpm_min, bpm_max, instrumental_only, key)
    found = [item.track.features for item in search(tracks, filters=filters).items]

    # Assert
    assert bpm_min is None or all(features.bpm >= bpm_min for features in found)
    assert bpm_max is None or all(features.bpm <= bpm_max for features in found)
    assert not instrumental_only or all(song.moods[MOOD_INSTRUMENTAL] >= 0.5 for song in found)
    assert key is None or all(features.key == key for features in found)


@given(catalogs, st.integers(1, 6))
def test_every_song_is_a_result_or_is_counted_as_removed(tracks, limit):
    # Act: no filters, and fewer songs than places for candidates
    result = search(tracks, limit=limit)

    # Assert
    shared = sum(track.tenant_id == SHARED_CATALOG for track in tracks)
    assert len(result.items) + sum(result.removal_counts.values()) == shared


@given(catalogs, st.randoms(use_true_random=False))
def test_order_of_songs_in_the_catalog_does_not_matter(tracks, random):
    # Arrange
    shuffled = random.sample(tracks, len(tracks))

    # Act & Assert
    assert search(tracks) == search(shuffled)

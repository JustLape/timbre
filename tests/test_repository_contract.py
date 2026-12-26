"""What every song catalog must do, whatever it keeps the songs in.

Each test runs once for every catalog in CATALOGS. A new one, for example a database, is added there
and gets all these tests. Then it can replace the others, and the search will not notice.
"""

from dataclasses import asdict, replace

import pytest

from tests.conftest import build_track, write_catalog
from timbre.adapters.in_memory import InMemoryCatalog
from timbre.adapters.json_catalog import JsonCatalogRepository
from timbre.domain.constants import MOOD_INSTRUMENTAL, SHARED_CATALOG
from timbre.domain.models import FilterSpec

CATALOGS = {
    "in memory": lambda tracks, folder: InMemoryCatalog(tracks),
    "in a file": lambda tracks, folder: JsonCatalogRepository(
        write_catalog(folder, [asdict(track) for track in tracks])
    ),
}


@pytest.fixture(params=CATALOGS.values(), ids=CATALOGS.keys())
def make_catalog(request, tmp_path):
    return lambda tracks: request.param(tracks, tmp_path)


# --- Songs to search by ---------------------------------------------------------------------------


def test_song_comes_back_exactly_as_it_was_stored(make_catalog):
    # Arrange
    shared = build_track("s-1", title="Žiema", cosine_to_query=0.3)
    own = build_track("m-1", tenant_id="t-77", key="", moods={})
    catalog = make_catalog([shared, own])

    # Act & Assert
    assert catalog.get_track("t-77", "s-1") == shared
    assert catalog.get_track("t-77", "m-1") == own


def test_song_of_another_tenant_looks_like_one_that_does_not_exist(make_catalog):
    # Arrange
    catalog = make_catalog([build_track("m-2", title="Secret", tenant_id="t-88")])

    # Act & Assert
    for tenant_id in ("t-77", SHARED_CATALOG):
        assert catalog.get_track(tenant_id, "m-2") is catalog.get_track(tenant_id, "none") is None
        assert catalog.find_by_title_artist(tenant_id, "Secret") == []


@pytest.mark.parametrize("own_first", [True, False])
def test_own_song_hides_a_shared_one_with_the_same_id(make_catalog, own_first):
    # Arrange: a tenant cannot know which ids the shared catalog uses
    own = build_track("x", title="Own", tenant_id="t-77", axis=1)
    shared = build_track("x", title="Shared", axis=2)
    catalog = make_catalog([own, shared] if own_first else [shared, own])

    # Act & Assert: the order of the songs does not matter
    assert catalog.get_track("t-77", "x") == own
    assert catalog.get_track("t-88", "x") == catalog.get_track(SHARED_CATALOG, "x") == shared
    # A title gives an id, and the id then searches or removes. Otherwise "remove Shared" would
    # remove Own.
    assert catalog.find_by_title_artist("t-77", "Shared") == []
    assert catalog.find_by_title_artist("t-88", "Shared") == [shared]


def test_all_songs_with_the_title_are_found_and_sorted_by_id(make_catalog):
    # Arrange
    second = build_track("s-2", title="Home", artist="Edward", axis=1)
    first = build_track("s-1", title="Home", artist="Michael", axis=2)
    catalog = make_catalog([second, first, build_track("s-3", title="Homeland", axis=3)])

    # Act & Assert
    assert catalog.find_by_title_artist("t-77", "  hOME ") == [first, second]
    assert catalog.find_by_title_artist("t-77", "Home", "EDWARD") == [second]


# --- Songs that can be results --------------------------------------------------------------------


def test_candidates_are_the_closest_songs_from_the_closest_one(make_catalog):
    # Arrange: more songs than places, stored in a mixed order, two of them equally close
    similarity = {"s-3": 0.5, "s-5": 0.9, "s-1": 0.2, "s-4": 0.7, "s-2": 0.7}
    tracks = [
        build_track(song_id, artist=song_id, cosine_to_query=cosine, axis=axis)
        for axis, (song_id, cosine) in enumerate(similarity.items(), start=1)
    ]
    query = build_track("Q", artist="Me")

    # Act
    pool = make_catalog([query, *tracks]).fetch_candidates("t-77", query, FilterSpec(), 4)

    # Assert: the id decides between equal ones, the farthest song has no place
    assert [track.song_id for track in pool.candidates] == ["s-5", "s-2", "s-4", "s-3"]


def test_only_shared_songs_of_the_same_model_are_candidates(make_catalog, second_model):
    # Arrange
    query = build_track("Q", artist="Me", tenant_id="t-77")
    other_model = replace(query.features, vector=(1.0, 0.0, 0.0), feature_set=second_model)
    tracks = [
        query,
        build_track("s-2", artist="Two", features=other_model),
        build_track("s-1", artist="One", cosine_to_query=0.8),
        build_track("m-1", artist="Three", tenant_id="t-77", axis=2),
        build_track("m-2", artist="Four", tenant_id="t-88", axis=3),
    ]

    # Act
    pool = make_catalog(tracks).fetch_candidates("t-77", query, FilterSpec(), 200)

    # Assert
    assert [track.song_id for track in pool.candidates] == ["s-1"]
    assert pool.visible_count == 1


def test_songs_are_counted_before_and_after_every_filter(make_catalog):
    # Arrange: name, artist, tempo, key, how instrumental
    rows = [
        ("good", "A", 122.0, "8A", 0.9),
        ("edge", "B", 120.0, "8a", 0.5),
        ("slow", "C", 119.9, "8A", 0.9),
        ("sung", "D", 122.0, "8A", 0.4),
        ("key", "E", 122.0, "9A", 0.9),
        ("all wrong", "F", 90.0, "", 0.0),
        ("mood unknown", "G", 122.0, "8A", None),
        ("mine", "Me feat. A", 122.0, "8A", 0.9),
        ("mine too", "ME", 90.0, "8A", 0.9),
    ]
    tracks = [
        build_track(
            name,
            artist=artist,
            bpm=bpm,
            key=key,
            moods={} if instrumental is None else {MOOD_INSTRUMENTAL: instrumental},
            cosine_to_query=0.8,
            axis=axis,
        )
        for axis, (name, artist, bpm, key, instrumental) in enumerate(rows, start=1)
    ]
    query = build_track("Q", artist="Me")
    filters = FilterSpec(bpm_min=120.0, bpm_max=122.0, instrumental_only=True, key="8A")

    # Act
    pool = make_catalog([query, *tracks]).fetch_candidates("t-77", query, filters, 200)

    # Assert: every filter is counted alone, and the songs of the query's artist separately
    assert {track.song_id for track in pool.candidates} == {"good", "edge"}
    assert pool.visible_count == 7
    assert pool.survivors_per_filter == {"bpm": 5, "instrumental": 4, "key": 5}
    assert pool.by_query_artist == 1


# --- Songs that can be removed --------------------------------------------------------------------


def test_only_an_own_song_can_be_removed(make_catalog):
    # Arrange: the same id has three owners
    tracks = [
        build_track("x", title=owner, tenant_id=owner, axis=axis)
        for axis, owner in enumerate(("t-88", "t-77", SHARED_CATALOG), start=1)
    ]
    catalog = make_catalog(tracks)

    # Act & Assert
    assert catalog.remove_track(SHARED_CATALOG, "x") is False
    assert catalog.remove_track("t-77", "none") is False
    assert catalog.remove_track("t-77", "x") is True
    assert catalog.remove_track("t-77", "x") is False
    assert catalog.get_track("t-77", "x") == tracks[2]
    assert catalog.get_track("t-88", "x") == tracks[0]

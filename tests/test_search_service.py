"""The whole search, from a request to results, over a catalog in memory."""

import math
from dataclasses import replace
from itertools import combinations

import pytest

from tests.conftest import build_features, build_track
from timbre.adapters.in_memory import InMemoryCatalog
from timbre.app.search_service import SearchService
from timbre.domain.constants import MOOD_INSTRUMENTAL
from timbre.domain.errors import ErrorCode, TimbreError
from timbre.domain.models import CandidatePool, FilterSpec


def make_service(tracks) -> SearchService:
    return SearchService(InMemoryCatalog(tracks))


@pytest.fixture
def three_candidates(monkeypatch) -> None:
    """Take only 3 candidates and not 200, so that a test needs only a few songs."""
    monkeypatch.setattr("timbre.app.search_service.POOL_SIZE", 3)


@pytest.mark.stage2
def test_narrow_filter_gives_a_partial_result(filter_catalog_tracks):
    # Arrange: 4 songs pass the filter, 10 are requested
    service = make_service(filter_catalog_tracks)

    # Act
    result = service.search(
        tenant_id="t-77",
        song_id="Q",
        filters=FilterSpec(bpm_min=121.0, bpm_max=123.0),
        limit=10,
    )

    # Assert: neither an error nor an empty list
    assert len(result.items) == 4
    assert result.is_partial is True


@pytest.mark.stage2
def test_partial_result_names_the_most_restricting_filter(filter_catalog_tracks):
    # Arrange
    service = make_service(filter_catalog_tracks)

    # Act
    result = service.search(
        tenant_id="t-77",
        song_id="Q",
        filters=FilterSpec(bpm_min=121.0, bpm_max=123.0),
        limit=10,
    )

    # Assert
    assert result.most_restricting_filter == "bpm"


@pytest.mark.stage2
def test_removed_duplicates_do_not_blame_a_filter(document_query, document_candidates):
    # Arrange: no filters, so only duplicates and the artist limit shorten the list
    service = make_service([document_query, *document_candidates])

    # Act
    result = service.search(tenant_id="t-77", song_id="Q", filters=FilterSpec(), limit=10)

    # Assert
    assert result.is_partial is True
    assert result.most_restricting_filter is None


@pytest.mark.stage2
def test_search_by_a_missing_song_is_not_found(document_query, document_candidates):
    # Arrange
    service = make_service([document_query, *document_candidates])

    # Act & Assert
    with pytest.raises(TimbreError) as info:
        service.search(tenant_id="t-77", song_id="missing", filters=FilterSpec(), limit=10)
    assert info.value.code is ErrorCode.TRACK_NOT_FOUND


@pytest.mark.stage2
def test_every_result_has_at_least_two_explanations(document_query, document_candidates):
    # Arrange
    service = make_service([document_query, *document_candidates])

    # Act
    result = service.search(tenant_id="t-77", song_id="Q", filters=FilterSpec(), limit=10)

    # Assert
    assert result.items
    assert all(len(item.explanations) >= 2 for item in result.items)


@pytest.mark.stage2
def test_first_result_has_the_best_score(filter_catalog_tracks):
    """The scores do not have to fall all the way: diversity may move a lower one up.

    Only the first place is certain, because the first song is chosen without a penalty.
    """
    # Arrange
    service = make_service(filter_catalog_tracks)

    # Act
    result = service.search(tenant_id="t-77", song_id="Q", filters=FilterSpec(), limit=10)

    # Assert
    scores = [item.total_score for item in result.items]
    assert scores[0] == max(scores)


@pytest.mark.stage2
def test_same_request_gives_the_same_order(filter_catalog_tracks):
    # Arrange
    service = make_service(filter_catalog_tracks)

    # Act
    orders = [
        [
            item.track.song_id
            for item in service.search(
                tenant_id="t-77", song_id="Q", filters=FilterSpec(), limit=10
            ).items
        ]
        for _ in range(5)
    ]

    # Assert
    assert all(order == orders[0] for order in orders)


@pytest.mark.stage2
def test_query_song_is_not_among_the_results(filter_catalog_tracks):
    # Arrange
    service = make_service(filter_catalog_tracks)

    # Act
    result = service.search(tenant_id="t-77", song_id="Q", filters=FilterSpec(), limit=10)

    # Assert
    assert "Q" not in [item.track.song_id for item in result.items]


@pytest.mark.stage2
def test_results_have_no_songs_that_fail_the_filter(filter_catalog_tracks):
    # Arrange: the songs that fail are closer to the query and would come first without a filter
    service = make_service(filter_catalog_tracks)

    # Act
    result = service.search(
        tenant_id="t-77",
        song_id="Q",
        filters=FilterSpec(bpm_min=121.0, bpm_max=123.0),
        limit=10,
    )

    # Assert
    assert all(121.0 <= item.track.features.bpm <= 123.0 for item in result.items)


@pytest.mark.stage2
def test_limit_of_zero_is_an_invalid_filter(filter_catalog_tracks):
    # Act & Assert
    with pytest.raises(TimbreError) as info:
        make_service(filter_catalog_tracks).search(
            tenant_id="t-77", song_id="Q", filters=FilterSpec(), limit=0
        )
    assert info.value.code is ErrorCode.INVALID_FILTER


@pytest.mark.stage2
def test_reversed_tempo_range_is_an_invalid_filter(filter_catalog_tracks):
    # Act & Assert
    with pytest.raises(TimbreError) as info:
        make_service(filter_catalog_tracks).search(
            tenant_id="t-77",
            song_id="Q",
            filters=FilterSpec(bpm_min=130.0, bpm_max=118.0),
            limit=10,
        )
    assert info.value.code is ErrorCode.INVALID_FILTER


@pytest.mark.stage2
def test_artist_limit_of_zero_is_an_invalid_filter(filter_catalog_tracks):
    """Without this check the answer would be an empty list and no reason."""
    # Act & Assert
    with pytest.raises(TimbreError) as info:
        make_service(filter_catalog_tracks).search(
            tenant_id="t-77",
            song_id="Q",
            filters=FilterSpec(),
            limit=10,
            artist_limit=0,
        )
    assert info.value.code is ErrorCode.INVALID_FILTER


@pytest.mark.stage2
def test_removed_songs_are_counted(document_query, document_candidates):
    # Arrange: K2 is a duplicate, K3 and K6 are over the artist limit
    service = make_service([document_query, *document_candidates])

    # Act
    result = service.search(tenant_id="t-77", song_id="Q", filters=FilterSpec(), limit=10)

    # Assert
    assert result.removal_counts["duplicates"] >= 1
    assert result.removal_counts["artist_limit"] >= 2


@pytest.mark.stage2
def test_filters_that_reject_the_same_songs_are_still_blamed():
    """Both filters let the same number of songs through, but that is fewer than all songs."""
    # Arrange: 6 songs, both filters let the same 2 through
    tracks = [build_track("Q", title="Query", artist="A-1021", axis=1)]
    for index in range(2):
        tracks.append(
            build_track(
                f"G{index}",
                title=f"Good {index}",
                artist=f"Good artist {index}",
                features=build_features(
                    cosine_to_query=0.8,
                    axis=2 + index,
                    bpm=122.0,
                    moods={MOOD_INSTRUMENTAL: 0.9},
                ),
            )
        )
    for index in range(4):
        tracks.append(
            build_track(
                f"B{index}",
                title=f"Bad {index}",
                artist=f"Bad artist {index}",
                features=build_features(
                    cosine_to_query=0.9,
                    axis=10 + index,
                    bpm=60.0,
                    moods={MOOD_INSTRUMENTAL: 0.1},
                ),
            )
        )

    # Act
    result = make_service(tracks).search(
        tenant_id="t-77",
        song_id="Q",
        filters=FilterSpec(bpm_min=121.0, bpm_max=123.0, instrumental_only=True),
        limit=10,
    )

    # Assert
    assert len(result.items) == 2
    assert result.most_restricting_filter is not None


def test_copy_of_the_query_under_another_name_is_a_duplicate():
    # Arrange: the same recording with another title and artist. The cosine of 0.98 is not a copy.
    service = make_service(
        [
            build_track("Q", title="Query", artist="Me"),
            build_track("copy", title="Other", artist="Else", cosine_to_query=0.981, axis=1),
            build_track("near", title="Near", artist="Near", cosine_to_query=0.98, axis=2),
        ]
    )

    # Act
    result = service.search(tenant_id="t-77", song_id="Q", filters=FilterSpec())

    # Assert
    assert [item.track.song_id for item in result.items] == ["near"]
    assert result.removal_counts == {"duplicates": 1, "artist_limit": 0, "diversity": 0}


@pytest.mark.parametrize(("first", "second"), list(combinations(range(4), 2)))
def test_copies_are_found_wherever_they_stand_among_the_candidates(first, second):
    # Arrange: four candidates, the closest one first. Two of them are the same recording.
    axes = [1, 2, 3, 4]
    axes[second] = axes[first]
    songs = [
        build_track(
            f"s-{i}", title=f"Song {i}", artist=f"By {i}", cosine_to_query=0.8 - i / 100, axis=axis
        )
        for i, axis in enumerate(axes)
    ]
    service = make_service([build_track("Q", title="Query", artist="Me"), *songs])

    # Act
    result = service.search(tenant_id="t-77", song_id="Q", filters=FilterSpec())

    # Assert
    assert result.removal_counts["duplicates"] == 1
    assert f"s-{second}" not in [item.track.song_id for item in result.items]


def test_song_by_the_query_artist_does_not_push_out_a_copy_of_itself():
    # Arrange: two recordings that sound the same, their cosine is 0.9815. The closer one is by the
    # query's artist. If it left after the duplicates, it would take the other one with it.
    service = make_service(
        [
            build_track("Q", title="Query", artist="Me"),
            build_track("mine", title="Mine", artist="Me", cosine_to_query=0.9, axis=1),
            build_track("other", title="Other", artist="Else", cosine_to_query=0.8, axis=1),
        ]
    )

    # Act
    result = service.search(tenant_id="t-77", song_id="Q", filters=FilterSpec())

    # Assert
    assert [item.track.song_id for item in result.items] == ["other"]


def test_songs_by_the_query_artist_do_not_take_the_places_of_others(three_candidates):
    # Arrange: the three closest songs are by the query's artist
    own = [
        build_track(f"own-{i}", title=f"Own {i}", artist="Me", cosine_to_query=0.95, axis=1 + i)
        for i in range(3)
    ]
    other = build_track("other", title="Other", artist="Else", cosine_to_query=0.8, axis=10)
    service = make_service([build_track("Q", title="Query", artist="Me"), *own, other])

    # Act
    result = service.search(tenant_id="t-77", song_id="Q", filters=FilterSpec())

    # Assert
    assert [item.track.song_id for item in result.items] == ["other"]
    assert result.removal_counts["artist_limit"] == 3


def test_songs_by_the_query_artist_are_counted_only_if_they_pass_the_filters():
    # Arrange: without the artist rule, two of the three songs could have been results
    service = make_service(
        [
            build_track("Q", title="Query", artist="Me", bpm=122.0),
            build_track("in-1", title="In 1", artist="Me", bpm=122.0, cosine_to_query=0.9, axis=1),
            build_track(
                "in-2", title="In 2", artist="ME feat. Mara", bpm=122.0, cosine_to_query=0.9, axis=2
            ),
            build_track("out", title="Out", artist="Me", bpm=60.0, cosine_to_query=0.9, axis=3),
        ]
    )

    # Act
    result = service.search(
        tenant_id="t-77", song_id="Q", filters=FilterSpec(bpm_min=121.0, bpm_max=123.0)
    )

    # Assert
    assert result.items == []
    assert result.removal_counts["artist_limit"] == 2


def test_filter_is_not_blamed_when_enough_songs_passed_it(three_candidates):
    # Arrange: the filter removes one song, but the rest still fill all places for candidates. The
    # list is short because they are by one artist.
    passes = [
        build_track(f"s-{i}", title=f"Song {i}", artist="One", cosine_to_query=0.8, axis=1 + i)
        for i in range(3)
    ]
    fails = build_track("slow", title="Slow", artist="Two", bpm=60.0, cosine_to_query=0.8, axis=10)
    service = make_service([build_track("Q", title="Query", artist="Me"), *passes, fails])

    # Act
    result = service.search(tenant_id="t-77", song_id="Q", filters=FilterSpec(bpm_min=100.0))

    # Assert
    assert result.is_partial is True
    assert result.most_restricting_filter is None


def test_filter_is_not_blamed_when_nothing_is_missing(filter_catalog_tracks):
    # Arrange: 4 songs pass the filter and 4 are requested
    service = make_service(filter_catalog_tracks)

    # Act
    result = service.search(
        tenant_id="t-77", song_id="Q", filters=FilterSpec(bpm_min=121.0, bpm_max=123.0), limit=4
    )

    # Assert
    assert result.is_partial is False
    assert result.most_restricting_filter is None


def test_filter_is_not_blamed_for_songs_that_could_not_be_results():
    # Arrange: the filter removes only a song by the query's artist
    service = make_service(
        [
            build_track("Q", title="Query", artist="Me"),
            build_track("own", title="Own", artist="Me", bpm=60.0, cosine_to_query=0.8, axis=1),
            build_track("other", title="Other", artist="Else", cosine_to_query=0.8, axis=2),
        ]
    )

    # Act
    result = service.search(tenant_id="t-77", song_id="Q", filters=FilterSpec(bpm_min=100.0))

    # Assert
    assert [item.track.song_id for item in result.items] == ["other"]
    assert result.most_restricting_filter is None


@pytest.mark.parametrize("side", ["bpm_min", "bpm_max"])
@pytest.mark.parametrize("limit", [math.nan, math.inf, -math.inf])
def test_tempo_limit_that_is_not_a_number_is_an_invalid_filter(side, limit):
    # Arrange: nothing is smaller or larger than NaN, so no song would pass such a filter
    service = make_service([build_track("Q", title="Query", artist="Me")])

    # Act & Assert
    with pytest.raises(TimbreError) as info:
        service.search(tenant_id="t-77", song_id="Q", filters=FilterSpec(**{side: limit}))
    assert info.value.code is ErrorCode.INVALID_FILTER


def test_songs_of_another_model_are_not_compared(second_model):
    # Arrange: the numbers of two models mean different things
    other_model = replace(build_features(), vector=(1.0, 0.0, 0.0), feature_set=second_model)
    service = make_service(
        [
            build_track("Q", title="Query", artist="Me"),
            build_track("same", title="Same", artist="One", cosine_to_query=0.8, axis=1),
            build_track("other", title="Other", artist="Two", features=other_model),
        ]
    )

    # Act
    result = service.search(tenant_id="t-77", song_id="Q", filters=FilterSpec())

    # Assert
    assert [item.track.song_id for item in result.items] == ["same"]


def test_catalog_that_mixes_models_is_an_error(second_model):
    # Arrange: a catalog with a mistake, it offers a song of another model
    other_model = replace(build_features(), vector=(1.0, 0.0, 0.0), feature_set=second_model)

    class WrongCatalog(InMemoryCatalog):
        def fetch_candidates(self, *args) -> CandidatePool:
            return CandidatePool([build_track("s-1", features=other_model)], 1, {}, 0)

    # Act & Assert: better no answer than one that means nothing
    message = "feature sets differ: the query has 'synthetic-v1', 's-1' has 'other-v1'"
    with pytest.raises(ValueError, match=f"^{message}$"):
        SearchService(WrongCatalog([])).search_similar(
            tenant_id="t-77", query=build_track("Q"), filters=FilterSpec()
        )


@pytest.mark.parametrize(
    ("weights", "stays"),
    [
        ({"vector": 1.0}, "s-3"),  # sounds the closest
        ({"tempo": 1.0}, "s-1"),  # s-1 and s-2 have the tempo of the query, the id decides
    ],
)
def test_artist_keeps_the_song_with_the_best_total(weights, stays):
    # Arrange: three songs by one artist, the catalog gives s-3 first
    service = make_service(
        [
            build_track("Q", title="Query", artist="Me"),
            build_track("s-1", title="One", artist="X", cosine_to_query=0.5, axis=1),
            build_track("s-2", title="Two", artist="X", cosine_to_query=0.7, axis=2),
            build_track("s-3", title="Three", artist="X", cosine_to_query=0.9, axis=3, bpm=100.0),
        ]
    )

    # Act
    result = service.search(tenant_id="t-77", song_id="Q", filters=FilterSpec(), weights=weights)

    # Assert
    assert [item.track.song_id for item in result.items] == [stays]


def test_tempo_range_can_be_a_single_tempo(filter_catalog_tracks):
    # Act
    result = make_service(filter_catalog_tracks).search(
        tenant_id="t-77", song_id="Q", filters=FilterSpec(bpm_min=122.0, bpm_max=122.0)
    )

    # Assert
    assert {item.track.features.bpm for item in result.items} == {122.0}


def test_query_does_not_have_to_be_in_the_catalog():
    # Arrange: a song that was just uploaded and is not saved anywhere
    uploaded = build_track("new", title="New", artist="Me", tenant_id="t-77")
    service = make_service(
        [build_track("s-1", title="Song", artist="One", cosine_to_query=0.8, axis=1)]
    )

    # Act
    result = service.search_similar(tenant_id="t-77", query=uploaded, filters=FilterSpec())

    # Assert
    assert [item.track.song_id for item in result.items] == ["s-1"]


@pytest.mark.parametrize(
    ("wrong", "code"),
    [
        ({"weights": {"vector": 2.0}}, ErrorCode.INVALID_WEIGHT),
        ({"limit": 0}, ErrorCode.INVALID_FILTER),
    ],
)
def test_wrong_request_is_refused_before_any_song_is_looked_for(wrong, code):
    # Arrange: the catalog is empty, so a search for the song would say "not found"
    service = make_service([])
    query = build_track("Q")

    # Act & Assert
    with pytest.raises(TimbreError) as by_id:
        service.search(tenant_id="t-77", song_id="Q", filters=FilterSpec(), **wrong)
    with pytest.raises(TimbreError) as by_song:
        service.search_similar(tenant_id="t-77", query=query, filters=FilterSpec(), **wrong)
    assert by_id.value.code is by_song.value.code is code


def test_key_filter_keeps_only_songs_in_that_key():
    # Arrange: 8B and 9A go well with 8A, but the user asked for 8A itself
    keys = {"same": "8A", "small": "8a", "letter": "8B", "next": "9A", "unknown": ""}
    songs = [
        build_track(name, title=name, artist=name, key=key, cosine_to_query=0.8, axis=1 + axis)
        for axis, (name, key) in enumerate(keys.items())
    ]
    service = make_service([build_track("Q", title="Query", artist="Me"), *songs])

    # Act
    result = service.search(tenant_id="t-77", song_id="Q", filters=FilterSpec(key="8a"))

    # Assert
    assert {item.track.song_id for item in result.items} == {"same", "small"}
    assert result.most_restricting_filter == "key"


@pytest.mark.parametrize("key", ["13A", "8C", "A minor", ""])
def test_key_that_is_not_on_the_wheel_is_an_invalid_filter(key):
    # Arrange
    service = make_service([build_track("Q", title="Query", artist="Me")])

    # Act & Assert
    with pytest.raises(TimbreError) as info:
        service.search(tenant_id="t-77", song_id="Q", filters=FilterSpec(key=key))
    assert info.value.code is ErrorCode.INVALID_FILTER


def test_second_scenario_of_the_document_with_all_three_filters():
    # Arrange: tempo 121 to 123, only instrumental, key 8A. Four songs pass, ten are requested.
    # Each filter alone lets more songs through, and the tempo filter the fewest.
    def song(name, number, **features):
        return build_track(
            f"{name}{number}",
            title=f"{name} {number}",
            artist=f"Artist {name}{number}",
            cosine_to_query=0.8,
            axis=1 + number,
            **features,
        )

    passing = [song("pass", number, bpm=122.0) for number in range(4)]
    service = make_service(
        [
            build_track("Q", title="Query", artist="A-1021"),
            *passing,
            *[song("fast", number, bpm=150.0) for number in range(10, 16)],
            *[song("other-key", number, bpm=122.0, key="3B") for number in range(20, 23)],
            song("sung", 30, bpm=122.0, moods={MOOD_INSTRUMENTAL: 0.1}),
        ]
    )

    # Act
    result = service.search(
        tenant_id="t-77",
        song_id="Q",
        filters=FilterSpec(bpm_min=121.0, bpm_max=123.0, instrumental_only=True, key="8A"),
        limit=10,
    )

    # Assert
    assert sorted(item.track.song_id for item in result.items) == [
        "pass0",
        "pass1",
        "pass2",
        "pass3",
    ]
    assert result.is_partial is True
    assert result.most_restricting_filter == "bpm"

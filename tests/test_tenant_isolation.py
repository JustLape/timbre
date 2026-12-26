"""A tenant can neither read nor change the songs of another tenant.

There is a test for each of the three questions: what a tenant can search by, get as a result and
remove. Both tenants have songs with the same ids. If the ids differed, the tests would pass even
without any protection.
"""

import pytest

from tests.conftest import build_track
from timbre.adapters.in_memory import InMemoryCatalog
from timbre.app.search_service import SearchService
from timbre.domain.constants import SHARED_CATALOG
from timbre.domain.errors import ErrorCode, TimbreError
from timbre.domain.models import FilterSpec


@pytest.mark.stage2
def test_search_never_returns_songs_of_another_tenant(catalog_with_two_accounts):
    # Arrange
    service = SearchService(InMemoryCatalog(catalog_with_two_accounts))

    # Act
    result = service.search(tenant_id="t-77", song_id="s-100", filters=FilterSpec(), limit=10)

    # Assert
    assert result.items
    assert all(item.track.tenant_id == SHARED_CATALOG for item in result.items)
    assert not any(item.track.tenant_id == "t-88" for item in result.items)


@pytest.mark.stage2
def test_own_uploads_are_never_results(catalog_with_two_accounts):
    # Arrange: t-77 has uploads that are close to the query
    service = SearchService(InMemoryCatalog(catalog_with_two_accounts))

    # Act
    result = service.search(tenant_id="t-77", song_id="s-100", filters=FilterSpec(), limit=10)

    # Assert: even their owner does not get them
    assert not any(item.track.tenant_id == "t-77" for item in result.items)


@pytest.mark.stage2
def test_shared_song_is_visible_to_everyone(catalog_with_two_accounts):
    # Arrange
    catalog = InMemoryCatalog(catalog_with_two_accounts)

    # Act & Assert
    assert catalog.get_track("t-77", "s-900") is not None
    assert catalog.get_track("t-88", "s-900") is not None
    assert catalog.get_track(SHARED_CATALOG, "s-900") is not None


@pytest.mark.stage2
def test_visitor_searches_only_the_shared_catalog(catalog_with_two_accounts):
    # Arrange: a visitor uses the id of the shared catalog
    service = SearchService(InMemoryCatalog(catalog_with_two_accounts))

    # Act
    result = service.search(
        tenant_id=SHARED_CATALOG, song_id="s-900", filters=FilterSpec(), limit=10
    )

    # Assert
    assert result.items
    assert all(item.track.tenant_id == SHARED_CATALOG for item in result.items)


@pytest.mark.stage2
def test_song_of_another_tenant_is_not_found_by_id(catalog_with_two_accounts):
    # Arrange: s-999 exists, but only for t-88
    catalog = InMemoryCatalog(catalog_with_two_accounts)
    assert catalog.get_track("t-88", "s-999") is not None
    service = SearchService(catalog)

    # Act & Assert: t-77 knows the id and still finds nothing
    with pytest.raises(TimbreError) as info:
        service.search(tenant_id="t-77", song_id="s-999", filters=FilterSpec(), limit=10)
    assert info.value.code is ErrorCode.TRACK_NOT_FOUND


@pytest.mark.stage2
def test_tenant_id_is_required(catalog_with_two_accounts):
    # Arrange
    service = SearchService(InMemoryCatalog(catalog_with_two_accounts))

    # Act & Assert
    with pytest.raises(TypeError):
        service.search(song_id="s-100", filters=FilterSpec(), limit=10)


@pytest.mark.stage2
def test_song_of_another_tenant_cannot_be_removed(catalog_with_two_accounts):
    # Arrange: s-999 belongs to t-88
    catalog = InMemoryCatalog(catalog_with_two_accounts)
    service = SearchService(catalog)

    # Act & Assert
    with pytest.raises(TimbreError) as info:
        service.remove(tenant_id="t-77", song_id="s-999")
    assert info.value.code is ErrorCode.TRACK_NOT_FOUND

    # The song is still there for its owner
    assert catalog.get_track("t-88", "s-999") is not None


@pytest.mark.stage2
def test_shared_song_cannot_be_removed(catalog_with_two_accounts):
    # Arrange: everyone sees s-900, but no tenant owns it
    catalog = InMemoryCatalog(catalog_with_two_accounts)
    service = SearchService(catalog)

    # Act & Assert
    with pytest.raises(TimbreError) as info:
        service.remove(tenant_id="t-77", song_id="s-900")
    assert info.value.code is ErrorCode.TRACK_NOT_FOUND
    assert catalog.get_track("t-77", "s-900") is not None


def test_refusal_to_remove_tells_a_shared_song_from_one_that_does_not_exist():
    # Arrange
    tracks = [build_track("s-1"), build_track("m-2", tenant_id="t-88", axis=1)]
    service = SearchService(InMemoryCatalog(tracks))

    # Act
    messages = {}
    for song_id in ("s-1", "m-2", "none"):
        with pytest.raises(TimbreError) as info:
            service.remove(tenant_id="t-77", song_id=song_id)
        messages[song_id] = info.value.message

    # Assert: a song of another tenant looks exactly like one that does not exist
    assert "tik skaitomas" in messages["s-1"]
    assert messages["m-2"].replace("m-2", "none") == messages["none"]


@pytest.mark.stage2
def test_visitor_cannot_remove_a_shared_song(catalog_with_two_accounts):
    # Arrange: using the id of the shared catalog does not make a visitor its owner
    catalog = InMemoryCatalog(catalog_with_two_accounts)
    service = SearchService(catalog)

    # Act & Assert
    with pytest.raises(TimbreError) as info:
        service.remove(tenant_id=SHARED_CATALOG, song_id="s-900")
    assert info.value.code is ErrorCode.TRACK_NOT_FOUND
    assert catalog.get_track(SHARED_CATALOG, "s-900") is not None


@pytest.mark.stage2
def test_own_song_is_removed_and_the_same_id_elsewhere_stays(catalog_with_two_accounts):
    # Arrange: both tenants have s-201. Without this test, the ones above would also pass if
    # `remove` did nothing at all.
    catalog = InMemoryCatalog(catalog_with_two_accounts)
    service = SearchService(catalog)

    # Act
    service.remove(tenant_id="t-77", song_id="s-201")

    # Assert
    assert catalog.get_track("t-77", "s-201") is None
    assert catalog.get_track("t-88", "s-201") is not None


@pytest.mark.parametrize("own_first", [True, False])
def test_own_song_wins_over_a_shared_one_with_the_same_id(own_first):
    # Arrange: a tenant cannot know which ids the shared catalog uses
    own = build_track("x", title="Own", tenant_id="t-77", axis=1)
    shared = build_track("x", title="Shared", axis=2)
    catalog = InMemoryCatalog([own, shared] if own_first else [shared, own])

    # Act & Assert: the order in the file does not matter
    assert catalog.get_track("t-77", "x") == own
    assert catalog.get_track("t-88", "x") == shared
    assert catalog.get_track(SHARED_CATALOG, "x") == shared


def test_title_never_leads_to_a_song_that_its_id_does_not_reach():
    # Arrange: the search by title gives an id, and the id is then used to search or to remove
    own = build_track("x", title="Own", tenant_id="t-77", axis=1)
    shared = build_track("x", title="Shared", axis=2)
    catalog = InMemoryCatalog([shared, own])

    # Act & Assert: otherwise "remove Shared" would remove Own
    assert catalog.find_by_title_artist("t-77", "Shared") == []
    assert catalog.find_by_title_artist("t-77", "Own") == [own]
    assert catalog.find_by_title_artist("t-88", "Shared") == [shared]


def test_shared_song_with_the_id_of_the_query_can_be_a_result():
    # Arrange: only the ids are the same, the songs are different
    own = build_track("x", title="Own", artist="Mine", tenant_id="t-77", axis=1)
    shared = build_track("x", title="Shared", artist="Other", cosine_to_query=0.8, axis=2)
    service = SearchService(InMemoryCatalog([own, shared]))

    # Act
    result = service.search(tenant_id="t-77", song_id="x", filters=FilterSpec())

    # Assert
    assert [item.track for item in result.items] == [shared]

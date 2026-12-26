"""Finding a song by its title, for someone who does not know its id.

The rules about tenants are the same as for ids. Otherwise a title, which is easy to guess, would
be a way around them.
"""

import unicodedata

import pytest

from tests.conftest import build_track
from timbre.adapters.in_memory import InMemoryCatalog
from timbre.app.search_service import SearchService
from timbre.domain.constants import SHARED_CATALOG
from timbre.domain.errors import ErrorCode, TimbreError


@pytest.mark.stage2
def test_song_is_found_by_title_and_artist(catalog_with_two_accounts):
    # Arrange
    service = SearchService(InMemoryCatalog(catalog_with_two_accounts))

    # Act
    found = service.find_song(
        tenant_id=SHARED_CATALOG,
        title="Shared song 0",
        artist="Shared artist 0",
    )

    # Assert
    assert [track.song_id for track in found] == ["s-900"]


@pytest.mark.stage2
def test_letter_case_and_outer_spaces_do_not_matter(catalog_with_two_accounts):
    # Arrange
    service = SearchService(InMemoryCatalog(catalog_with_two_accounts))

    # Act
    found = service.find_song(tenant_id=SHARED_CATALOG, title="  SHARED SONG 0  ")

    # Assert
    assert [track.song_id for track in found] == ["s-900"]


@pytest.mark.stage2
def test_artist_is_optional(catalog_with_two_accounts):
    # Arrange
    service = SearchService(InMemoryCatalog(catalog_with_two_accounts))

    # Act
    found = service.find_song(tenant_id=SHARED_CATALOG, title="Shared song 1")

    # Assert
    assert [track.song_id for track in found] == ["s-901"]


@pytest.mark.stage2
def test_wrong_artist_finds_nothing(catalog_with_two_accounts):
    # Arrange
    service = SearchService(InMemoryCatalog(catalog_with_two_accounts))

    # Act & Assert: the title is right, the artist is not
    with pytest.raises(TimbreError) as info:
        service.find_song(
            tenant_id=SHARED_CATALOG,
            title="Shared song 0",
            artist="Someone Else",
        )
    assert info.value.code is ErrorCode.TRACK_NOT_FOUND


@pytest.mark.stage2
def test_unknown_title_is_not_found(catalog_with_two_accounts):
    # Arrange
    service = SearchService(InMemoryCatalog(catalog_with_two_accounts))

    # Act & Assert
    with pytest.raises(TimbreError) as info:
        service.find_song(tenant_id=SHARED_CATALOG, title="No Such Song")
    assert info.value.code is ErrorCode.TRACK_NOT_FOUND


@pytest.mark.stage2
def test_all_songs_with_the_same_title_are_returned():
    # Arrange: two recordings with the same title and artist, as in most real catalogs
    tracks = [
        build_track("s-1", title="Billie Jean", artist="Michael Jackson", axis=1),
        build_track("s-2", title="Billie Jean", artist="Michael Jackson", axis=2),
    ]
    service = SearchService(InMemoryCatalog(tracks))

    # Act
    found = service.find_song(
        tenant_id=SHARED_CATALOG, title="Billie Jean", artist="Michael Jackson"
    )

    # Assert: the user chooses
    assert [track.song_id for track in found] == ["s-1", "s-2"]


@pytest.mark.stage2
def test_song_of_another_tenant_is_not_found_by_title(catalog_with_two_accounts):
    # Arrange
    service = SearchService(InMemoryCatalog(catalog_with_two_accounts))

    # Act & Assert: t-77 knows the title and still finds nothing
    with pytest.raises(TimbreError) as info:
        service.find_song(tenant_id="t-77", title="Only t-88 has this")
    assert info.value.code is ErrorCode.TRACK_NOT_FOUND


@pytest.mark.stage2
def test_own_upload_is_found_by_title(catalog_with_two_accounts):
    # Arrange: without this test, the one above would also pass if nothing were ever found
    service = SearchService(InMemoryCatalog(catalog_with_two_accounts))

    # Act
    found = service.find_song(tenant_id="t-88", title="Only t-88 has this")

    # Assert
    assert [track.song_id for track in found] == ["s-999"]


def test_song_is_found_in_either_unicode_form():
    # Arrange: one character, or a plain letter and a separate mark above it
    one, two = (unicodedata.normalize(form, "Žiema") for form in ("NFC", "NFD"))
    service = SearchService(InMemoryCatalog([build_track("s-1", title=two, artist=two)]))

    # Act
    found = service.find_song(tenant_id=SHARED_CATALOG, title=one, artist=one)

    # Assert
    assert [track.song_id for track in found] == ["s-1"]

"""The catalog file: how it is read and what happens to it when a song is removed."""

import json
from pathlib import Path

import pytest

from tests.conftest import catalog_text, make_entry, write_catalog
from timbre.adapters.json_catalog import JsonCatalogRepository
from timbre.domain.constants import SHARED_CATALOG


def ids_in(path: Path) -> list[str]:
    return [entry["song_id"] for entry in json.loads(path.read_text(encoding="utf-8"))["tracks"]]


# --- Songs that cannot be used --------------------------------------------------------------------


def test_tenant_learns_only_about_shared_and_own_skipped_songs(tmp_path):
    # Arrange: three damaged songs, one of each owner
    path = write_catalog(
        tmp_path,
        [
            make_entry("s-1", bpm=None),
            make_entry("m-1", "t-77", bpm=None),
            make_entry("m-2", "t-88", bpm=None),
        ],
    )

    # Act
    repo = JsonCatalogRepository(path)

    # Assert
    assert [song.song_id for song in repo.skipped_for("t-77")] == ["s-1", "m-1"]
    assert [song.song_id for song in repo.skipped_for("t-88")] == ["s-1", "m-2"]
    assert [song.song_id for song in repo.skipped_for(SHARED_CATALOG)] == ["s-1"]


def test_skipped_song_has_a_reason(tmp_path):
    # Arrange: the vector has 3 numbers
    path = write_catalog(tmp_path, [make_entry("s-1", vector=[1.0, 0.0, 0.0])])

    # Act
    (song,) = JsonCatalogRepository(path).skipped_for(SHARED_CATALOG)

    # Assert
    assert song.reason == "vektoriaus ilgis 3, turi būti 256"


@pytest.mark.parametrize("owner", [None, 77, ["t-77"]])
def test_skipped_song_without_an_owner_is_only_counted(tmp_path, owner):
    # Arrange: nobody knows whose song it is, so its id must not be shown to anyone
    entry = {**make_entry("m-1", bpm=None), "tenant_id": owner}
    path = write_catalog(tmp_path, [entry, make_entry("s-1")])

    # Act
    repo = JsonCatalogRepository(path)

    # Assert
    assert repo.skipped_without_owner == 1
    assert repo.skipped_for("t-77") == []
    assert repo.skipped_for(SHARED_CATALOG) == []


# --- Removing a song ------------------------------------------------------------------------------


def test_removing_a_song_changes_nothing_else_in_the_file(tmp_path):
    # Arrange
    before = make_entry("s-1")
    mine = make_entry("m-1", "t-77")
    after = make_entry("s-2")
    path = write_catalog(tmp_path, [before, mine, after])

    # Act
    removed = JsonCatalogRepository(path).remove_track("t-77", "m-1")

    # Assert: byte for byte the same file, only without the one entry
    assert removed is True
    assert path.read_bytes() == catalog_text([before, after]).encode("utf-8")


def test_removing_a_song_keeps_a_damaged_song_of_another_tenant(tmp_path):
    # Arrange: the song of t-88 has no tempo, so it is not loaded
    damaged = make_entry("m-2", "t-88", bpm=None)
    path = write_catalog(tmp_path, [make_entry("m-1", "t-77"), damaged])

    # Act
    JsonCatalogRepository(path).remove_track("t-77", "m-1")

    # Assert
    assert ids_in(path) == ["m-2"]


def test_removing_a_song_keeps_fields_the_program_does_not_know(tmp_path):
    # Arrange
    shared = {**make_entry("s-1"), "isrc": "LT0000000001"}
    path = write_catalog(tmp_path, [shared, make_entry("m-1", "t-77")], license="CC0")

    # Act
    JsonCatalogRepository(path).remove_track("t-77", "m-1")

    # Assert
    catalog = json.loads(path.read_text(encoding="utf-8"))
    assert catalog["license"] == "CC0"
    assert catalog["tracks"][0]["isrc"] == "LT0000000001"


def test_song_removed_by_another_program_does_not_come_back(tmp_path):
    # Arrange: two programs read the same file before either of them changes it
    path = write_catalog(
        tmp_path, [make_entry("m-1", "t-77"), make_entry("m-2", "t-77"), make_entry("s-1")]
    )
    first, second = JsonCatalogRepository(path), JsonCatalogRepository(path)

    # Act
    first.remove_track("t-77", "m-1")
    second.remove_track("t-77", "m-2")

    # Assert
    assert ids_in(path) == ["s-1"]


def test_same_id_of_another_tenant_stays_in_the_file(tmp_path):
    # Arrange
    path = write_catalog(tmp_path, [make_entry("m-1", "t-77"), make_entry("m-1", "t-88")])

    # Act
    JsonCatalogRepository(path).remove_track("t-77", "m-1")

    # Assert
    catalog = json.loads(path.read_text(encoding="utf-8"))
    assert [entry["tenant_id"] for entry in catalog["tracks"]] == ["t-88"]


@pytest.mark.parametrize("song_id", ["s-1", "m-2", "missing"])
def test_file_is_not_written_when_nothing_is_removed(tmp_path, song_id):
    # Arrange: a shared song, a song of another tenant and one that does not exist
    path = write_catalog(tmp_path, [make_entry("s-1"), make_entry("m-2", "t-88")])
    written_at = path.stat().st_mtime_ns

    # Act
    removed = JsonCatalogRepository(path).remove_track("t-77", song_id)

    # Assert
    assert removed is False
    assert path.stat().st_mtime_ns == written_at


def test_failed_removal_leaves_the_old_file_and_no_temporary_one(tmp_path, monkeypatch):
    # Arrange: Windows refuses to replace a file that another program holds open
    path = write_catalog(tmp_path, [make_entry("s-1"), make_entry("m-1", "t-77")])
    repo = JsonCatalogRepository(path)

    def refuse(self, target):
        raise PermissionError("the file is in use")

    monkeypatch.setattr(Path, "replace", refuse)

    # Act & Assert
    with pytest.raises(PermissionError):
        repo.remove_track("t-77", "m-1")
    assert ids_in(path) == ["s-1", "m-1"]
    assert [file.name for file in tmp_path.iterdir()] == ["catalog.json"]

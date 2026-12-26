"""The catalog file: how it is read and what happens to it when a song is removed."""

import json
from pathlib import Path

import pytest

from tests.conftest import unit_vector_with_cosine
from timbre.adapters.json_catalog import JsonCatalogRepository
from timbre.domain.constants import MOOD_DARK, MOOD_INSTRUMENTAL, SHARED_CATALOG


def make_entry(song_id: str, tenant_id: str = SHARED_CATALOG, **changes) -> dict:
    """One song as it is written in the file. `changes` replace its features."""
    return {
        "song_id": song_id,
        "tenant_id": tenant_id,
        "title": f"Title {song_id}",
        "artist": f"Artist {song_id}",
        "features": {
            "vector": list(unit_vector_with_cosine(0.8, axis=1)),
            "bpm": 124.0,
            "key": "8A",
            "key_confidence": 0.81,
            "loudness_lufs": -8.2,
            "moods": {MOOD_INSTRUMENTAL: 0.93, MOOD_DARK: 0.71},
            **changes,
        },
    }


def catalog_text(entries: list[dict], **fields) -> str:
    """The whole file, laid out the way `scripts/seed_catalog.py` writes it."""
    catalog = {"feature_set": "synthetic-v1", "generated_with_seed": 1, **fields, "tracks": entries}
    return json.dumps(catalog, ensure_ascii=False, indent=1) + "\n"


def write_catalog(folder: Path, entries: list[dict], **fields) -> Path:
    path = folder / "catalog.json"
    path.write_text(catalog_text(entries, **fields), encoding="utf-8", newline="\n")
    return path


def ids_in(path: Path) -> list[str]:
    return [entry["song_id"] for entry in json.loads(path.read_text(encoding="utf-8"))["tracks"]]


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

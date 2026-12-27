"""The catalog file: how it is read and what happens to it when a song is removed."""

import json
from pathlib import Path

import pytest

from tests.conftest import catalog_text, make_entry, write_catalog
from timbre.adapters.json_catalog import DEFAULT_CATALOG_PATH, JsonCatalogRepository
from timbre.domain.constants import MOOD_DARK, MOOD_INSTRUMENTAL, SHARED_CATALOG
from timbre.domain.errors import ErrorCode, TimbreError


def ids_in(path: Path) -> list[str]:
    return [entry["song_id"] for entry in json.loads(path.read_text(encoding="utf-8"))["tracks"]]


# --- Reading the file -----------------------------------------------------------------------------


@pytest.mark.parametrize(
    "text",
    ["", "{not json", "[1, 2]", '{"tracks": null}', '{"name": "some other file"}'],
)
def test_file_that_is_not_a_catalog_is_a_catalog_error(tmp_path, text):
    # Arrange
    path = tmp_path / "catalog.json"
    path.write_text(text, encoding="utf-8")

    # Act & Assert: the message says which file is wrong
    with pytest.raises(TimbreError) as info:
        JsonCatalogRepository(path)
    assert info.value.code is ErrorCode.CATALOG_ERROR
    assert str(path) in info.value.message


def test_file_in_another_encoding_is_a_catalog_error(tmp_path):
    # Arrange: cp1257 is the old encoding of Lithuanian Windows
    path = tmp_path / "catalog.json"
    path.write_text(catalog_text([{**make_entry("s-1"), "title": "Žiema"}]), encoding="cp1257")

    # Act & Assert
    with pytest.raises(TimbreError) as info:
        JsonCatalogRepository(path)
    assert info.value.code is ErrorCode.CATALOG_ERROR


def test_missing_file_is_a_catalog_error(tmp_path):
    # Act & Assert
    with pytest.raises(TimbreError) as info:
        JsonCatalogRepository(tmp_path / "missing.json")
    assert info.value.code is ErrorCode.CATALOG_ERROR
    assert "missing.json" in info.value.message


def test_song_can_name_another_model_than_the_file(tmp_path, second_model):
    # Arrange
    other = make_entry("s-2", vector=[1.0, 0.0, 0.0], feature_set=second_model)
    path = write_catalog(tmp_path, [make_entry("s-1"), other])

    # Act
    repo = JsonCatalogRepository(path)

    # Assert
    assert repo.skipped_for("t-77") == []
    assert repo.get_track("t-77", "s-1").features.feature_set == "synthetic-v1"
    assert repo.get_track("t-77", "s-2").features.feature_set == second_model


def test_model_of_the_file_is_the_model_of_its_songs(tmp_path, second_model):
    # Arrange
    path = write_catalog(
        tmp_path, [make_entry("s-1", vector=[1.0, 0.0, 0.0])], feature_set=second_model
    )

    # Act
    track = JsonCatalogRepository(path).get_track("t-77", "s-1")

    # Assert
    assert track is not None
    assert track.features.feature_set == second_model


def test_real_catalog_calls_the_moods_what_the_code_calls_them():
    # Act
    catalog = json.loads(DEFAULT_CATALOG_PATH.read_text(encoding="utf-8"))

    # Assert
    names = {name for entry in catalog["tracks"] for name in entry["features"]["moods"]}
    assert names == {MOOD_INSTRUMENTAL, MOOD_DARK}


def test_file_does_not_have_to_name_the_model(tmp_path):
    # Arrange
    path = tmp_path / "catalog.json"
    path.write_text(json.dumps({"tracks": [make_entry("s-1")]}), encoding="utf-8")

    # Act
    track = JsonCatalogRepository(path).get_track("t-77", "s-1")

    # Assert
    assert track is not None
    assert track.features.feature_set == "synthetic-v1"


def test_extra_measurements_are_read_whatever_their_names_are(tmp_path):
    # Arrange
    entries = [
        make_entry("s-1", extra={"no such thing yet": 3}),
        make_entry("s-2"),
        make_entry("s-3", extra={"energy": "high"}),
    ]

    # Act
    repo = JsonCatalogRepository(write_catalog(tmp_path, entries))

    # Assert
    assert repo.get_track("t-77", "s-1").features.extra == {"no such thing yet": 3.0}
    assert repo.get_track("t-77", "s-2").features.extra == {}
    (skipped,) = repo.skipped_for("t-77")
    assert (skipped.song_id, "energy" in skipped.reason) == ("s-3", True)


def test_invisible_mark_at_the_start_of_the_file_does_not_matter(tmp_path):
    # Arrange: some Windows editors put a mark (BOM) in front of the text
    path = tmp_path / "catalog.json"
    path.write_text(catalog_text([make_entry("s-1")]), encoding="utf-8-sig")

    # Act
    repo = JsonCatalogRepository(path)

    # Assert
    assert repo.get_track(SHARED_CATALOG, "s-1") is not None


@pytest.mark.parametrize("empty", [{}, {"key": None, "key_confidence": None, "moods": None}])
def test_key_and_moods_may_be_unknown(tmp_path, empty):
    # Arrange
    entry = make_entry("s-1")
    for name in ("key", "key_confidence", "moods"):
        del entry["features"][name]
    entry["features"].update(empty)

    # Act
    track = JsonCatalogRepository(write_catalog(tmp_path, [entry])).get_track("t-77", "s-1")

    # Assert
    assert track is not None
    assert (track.features.key, track.features.key_confidence) == ("", 0.0)
    assert track.features.moods == {}


# --- Songs that cannot be used --------------------------------------------------------------------


@pytest.mark.parametrize(
    ("change", "reason"),
    [
        ({"title": None}, "nėra lauko title"),
        ({"artist": 5}, "netinkama lauko artist reikšmė: 5"),
        ({"song_id": 5}, "netinkama lauko song_id reikšmė: 5"),
        ({"features": None}, "nėra lauko features"),
        ({"features": "x"}, "netinkama lauko features reikšmė: 'x'"),
        ({"features": {}}, "nėra lauko vector"),
    ],
)
def test_song_with_a_damaged_field_is_skipped(tmp_path, change, reason):
    # Arrange
    path = write_catalog(tmp_path, [{**make_entry("s-1"), **change}, make_entry("s-2")])

    # Act
    repo = JsonCatalogRepository(path)

    # Assert: the other song is still there
    assert [song.reason for song in repo.skipped_for(SHARED_CATALOG)] == [reason]
    assert repo.get_track(SHARED_CATALOG, "s-1") is None
    assert repo.get_track(SHARED_CATALOG, "s-2") is not None


@pytest.mark.parametrize(
    ("change", "reason"),
    [
        ({"bpm": None}, "nėra lauko bpm"),
        ({"bpm": "fast"}, "netinkama lauko bpm reikšmė: 'fast'"),
        ({"bpm": True}, "netinkama lauko bpm reikšmė: True"),
        ({"loudness_lufs": 10**400}, "int too large to convert to float"),
        ({"key": 8}, "netinkama lauko key reikšmė: 8"),
        ({"moods": [1]}, "netinkama lauko moods reikšmė: [1]"),
        ({"moods": {"dark": "very"}}, "netinkama lauko dark reikšmė: 'very'"),
        ({"vector": 5}, "netinkama lauko vector reikšmė: 5"),
        ({"vector": [1.0] + [None] * 255}, "vektoriaus reikšmė 1 nėra skaičius: nan"),
        ({"vector": [1.0] + ["0"] * 255}, "vektoriaus reikšmė 1 nėra skaičius: nan"),
        ({"vector": [True] + [0.0] * 255}, "vektoriaus reikšmė 0 nėra skaičius: nan"),
    ],
)
def test_song_with_a_damaged_feature_is_skipped(tmp_path, change, reason):
    # Arrange
    path = write_catalog(tmp_path, [make_entry("s-1", **change), make_entry("s-2")])

    # Act
    repo = JsonCatalogRepository(path)

    # Assert: the other song is still there
    assert [song.reason for song in repo.skipped_for(SHARED_CATALOG)] == [reason]
    assert repo.get_track(SHARED_CATALOG, "s-1") is None
    assert repo.get_track(SHARED_CATALOG, "s-2") is not None


def test_second_song_with_the_same_owner_and_id_is_skipped(tmp_path):
    # Arrange: one id names two songs of t-77. The song of t-88 is a different case.
    first = {**make_entry("m-1", "t-77"), "title": "First"}
    second = {**make_entry("m-1", "t-77"), "title": "Second"}
    path = write_catalog(tmp_path, [first, second, make_entry("m-1", "t-88")])

    # Act
    repo = JsonCatalogRepository(path)

    # Assert
    track = repo.get_track("t-77", "m-1")
    assert track is not None and track.title == "First"
    assert [song.reason for song in repo.skipped_for("t-77")] == ["toks id šiame kataloge jau yra"]
    assert repo.skipped_for("t-88") == []


def test_reason_does_not_repeat_a_long_value(tmp_path):
    # Arrange
    path = write_catalog(tmp_path, [make_entry("s-1", bpm="x" * 5000)])

    # Act
    (song,) = JsonCatalogRepository(path).skipped_for(SHARED_CATALOG)

    # Assert
    assert len(song.reason) < 100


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


def test_skipped_song_without_an_id_is_shown_with_a_question_mark(tmp_path):
    # Arrange
    path = write_catalog(tmp_path, [{**make_entry("s-1"), "song_id": None}])

    # Act
    (song,) = JsonCatalogRepository(path).skipped_for("t-77")

    # Assert
    assert (song.song_id, song.reason) == ("?", "nėra lauko song_id")


def test_skipped_song_has_a_reason(tmp_path):
    # Arrange: the vector has 3 numbers
    path = write_catalog(tmp_path, [make_entry("s-1", vector=[1.0, 0.0, 0.0])])

    # Act
    (song,) = JsonCatalogRepository(path).skipped_for(SHARED_CATALOG)

    # Assert
    assert song.reason == "vektoriaus ilgis 3, turi būti 256"


@pytest.mark.parametrize("owner", [None, 77, ["t-77"], "", " "])
def test_song_without_an_owner_is_only_counted(tmp_path, owner):
    # Arrange: nobody knows whose song it is, so its id must not be shown to anyone
    entry = {**make_entry("m-1"), "tenant_id": owner}
    path = write_catalog(tmp_path, [entry, make_entry("s-1")])

    # Act
    repo = JsonCatalogRepository(path)

    # Assert
    assert repo.skipped_without_owner == 1
    assert repo.skipped_for("t-77") == []
    assert repo.skipped_for(SHARED_CATALOG) == []
    assert repo.get_track(str(owner), "m-1") is None


def test_entry_that_is_not_a_song_is_only_counted(tmp_path):
    # Arrange
    path = write_catalog(tmp_path, ["x", None, 5, [], make_entry("s-1")])

    # Act
    repo = JsonCatalogRepository(path)

    # Assert
    assert repo.skipped_without_owner == 4
    assert repo.get_track(SHARED_CATALOG, "s-1") is not None


# --- Removing a song ------------------------------------------------------------------------------


def test_removing_a_song_changes_nothing_else_in_the_file(tmp_path):
    # Arrange
    before = {**make_entry("s-1"), "title": "Žiema"}
    mine = make_entry("m-1", "t-77")
    after = make_entry("s-2")
    path = write_catalog(tmp_path, [before, mine, after])

    # Act
    removed = JsonCatalogRepository(path).remove_track("t-77", "m-1")

    # Assert: byte for byte the same file, only without the one entry
    assert removed is True
    assert path.read_bytes() == catalog_text([before, after]).encode("utf-8")


def test_removing_a_song_keeps_everything_that_could_not_be_read(tmp_path):
    # Arrange: the song of t-88 has no tempo, and "x" is not a song at all
    damaged = make_entry("m-2", "t-88", bpm=None)
    path = write_catalog(tmp_path, ["x", make_entry("m-1", "t-77"), damaged])

    # Act
    JsonCatalogRepository(path).remove_track("t-77", "m-1")

    # Assert
    assert json.loads(path.read_text(encoding="utf-8"))["tracks"] == ["x", damaged]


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


def test_all_entries_of_the_song_are_removed_and_none_of_another_tenant(tmp_path):
    # Arrange: t-77 has the same id twice. If one entry stayed, the song would come back.
    path = write_catalog(
        tmp_path,
        [make_entry("m-1", "t-77"), make_entry("m-1", "t-88"), make_entry("m-1", "t-77", bpm=90.0)],
    )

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

"""The command line: its arguments, what it prints and its exit codes."""

import json

import pytest

from tests.conftest import make_entry, unit_vector_with_cosine, write_catalog
from timbre.cli import (
    FILTER_NAMES,
    build_parser,
    format_json,
    format_table,
    main,
    parse_weights,
)
from timbre.domain.errors import ErrorCode, TimbreError
from timbre.domain.models import SearchResult


@pytest.mark.stage2
def test_weights_are_read_by_name():
    # Act
    weights = parse_weights("vector=0.7,tempo=0.1")

    # Assert
    assert weights == {"vector": 0.7, "tempo": 0.1}


@pytest.mark.stage2
def test_spaces_around_weights_do_not_matter():
    # Act
    weights = parse_weights(" vector = 0.7 , tempo = 0.1 ")

    # Assert
    assert weights == {"vector": 0.7, "tempo": 0.1}


@pytest.mark.stage2
def test_weight_without_equals_sign_is_an_invalid_weight():
    # Act & Assert
    with pytest.raises(TimbreError) as info:
        parse_weights("wrong")
    assert info.value.code is ErrorCode.INVALID_WEIGHT


@pytest.mark.stage2
def test_weight_that_is_not_a_number_is_an_invalid_weight():
    # Act & Assert
    with pytest.raises(TimbreError) as info:
        parse_weights("vector=many")
    assert info.value.code is ErrorCode.INVALID_WEIGHT


@pytest.mark.stage2
def test_empty_list_of_weights_is_an_invalid_weight():
    # Act & Assert
    with pytest.raises(TimbreError) as info:
        parse_weights(",,")
    assert info.value.code is ErrorCode.INVALID_WEIGHT


@pytest.mark.stage2
def test_tenant_argument_is_required():
    # Act & Assert: wrong arguments end the program with code 2
    with pytest.raises(SystemExit) as info:
        build_parser().parse_args(["--song-id", "t-0000"])
    assert info.value.code == 2


@pytest.mark.stage2
def test_filters_have_lithuanian_names():
    # Assert
    assert FILTER_NAMES["bpm"] == "tempas"
    assert set(FILTER_NAMES) == {"bpm", "instrumental", "key"}


def test_empty_weights_are_not_the_default_ones(capsys):
    # Act
    exit_code = main(["--song-id", "s-1", "--tenant", "t-77", "--weights", ""])

    # Assert
    assert exit_code == 1
    assert capsys.readouterr().err.startswith("[NETINKAMAS_SVORIS] ")


@pytest.mark.parametrize(
    ("arguments", "refused"),
    [
        (["--artist", "Kepler Grove"], "--artist"),  # only narrows a title
        (["--remove", "--json"], "--json"),  # there are no results to print
        (["--rem"], "--rem"),  # a shortened name could remove a song by accident
    ],
)
def test_arguments_that_would_be_ignored_or_guessed_are_refused(arguments, refused, capsys):
    # Act
    with pytest.raises(SystemExit) as info:
        main(["--song-id", "s-1", "--tenant", "t-77", *arguments])

    # Assert: the last line is the reason, the lines above it are the usage
    assert info.value.code == 2
    assert refused in capsys.readouterr().err.splitlines()[-1]


def test_skipped_songs_are_listed_with_reasons(tmp_path, capsys):
    # Arrange: a damaged shared song, one of another tenant and one without an owner
    path = write_catalog(
        tmp_path,
        [
            make_entry("s-1"),
            make_entry("s-2", vector=[1.0]),
            make_entry("m-2", "t-88", vector=[1.0]),
            {**make_entry("m-3", vector=[1.0]), "tenant_id": None},
        ],
    )

    # Act
    exit_code = main(["--song-id", "s-1", "--tenant", "t-77", "--catalog", str(path)])

    # Assert: the search itself works
    assert exit_code == 0
    assert capsys.readouterr().err.splitlines() == [
        "Pastaba: praleista dainų, kurių duomenys netinkami: 1",
        "  s-2 – vektoriaus ilgis 1, turi būti 256",
        "Pastaba: praleista dainų, kurių savininkas nenurodytas: 1",
    ]


def test_filters_reach_the_search(tmp_path, capsys):
    # Arrange: every song but the last one fails exactly one filter
    changes = {
        "slow": {"bpm": 90.0},
        "fast": {"bpm": 150.0},
        "sung": {"moods": {"instrumental": 0.1}},
        "other key": {"key": "3B"},
        "good": {},
    }
    entries = [make_entry("query", vector=list(unit_vector_with_cosine(1.0)))]
    for axis, (name, features) in enumerate(changes.items(), start=1):
        vector = list(unit_vector_with_cosine(0.8, axis))
        entries.append({**make_entry(name, vector=vector, **features), "title": name})
    path = write_catalog(tmp_path, entries)
    search = ["--song-id", "query", "--tenant", "t-77", "--catalog", str(path), "--json"]
    filters = ["--bpm-min", "120", "--bpm-max", "130", "--instrumental-only", "--key", "8A"]

    # Act
    main(search)
    everything = json.loads(capsys.readouterr().out)["rezultatai"]
    main([*search, *filters])
    filtered = json.loads(capsys.readouterr().out)["rezultatai"]

    # Assert
    assert {song["daina"] for song in everything} == set(changes)
    assert [song["daina"] for song in filtered] == ["good"]


def test_songs_with_the_same_title_are_listed_to_choose_from(tmp_path, capsys):
    # Arrange
    path = write_catalog(
        tmp_path,
        [
            {**make_entry("s-1"), "title": "Home", "artist": "Michael"},
            {**make_entry("s-2"), "title": "Home", "artist": "Edward"},
        ],
    )

    # Act
    exit_code = main(["--title", "home", "--tenant", "t-77", "--catalog", str(path)])

    # Assert
    assert exit_code == 1
    assert capsys.readouterr().err.splitlines() == [
        "[KELIOS_DAINOS] Pagal „home“ rasta 2 dainos. Nurodyk vieną su --song-id:",
        "  s-1  Home — Michael",
        "  s-2  Home — Edward",
    ]


def test_damaged_catalog_is_one_line_with_a_code(tmp_path, capsys):
    # Arrange
    path = tmp_path / "catalog.json"
    path.write_text("{not json", encoding="utf-8")

    # Act
    exit_code = main(["--song-id", "s-1", "--tenant", "t-77", "--catalog", str(path)])

    # Assert
    assert exit_code == 1
    (line,) = capsys.readouterr().err.splitlines()
    assert line.startswith("[KATALOGO_KLAIDA] ")


@pytest.mark.parametrize(
    ("blamed", "message"),
    [
        ("bpm", "Rezultatų mažiau nei prašyta; labiausiai apribojo filtras: tempas"),
        (None, "Rezultatų mažiau nei prašyta, bet ne dėl filtrų"),
    ],
)
def test_table_says_why_there_are_fewer_songs(blamed, message):
    # Act
    table = format_table(SearchResult(items=[], is_partial=True, most_restricting_filter=blamed))

    # Assert
    assert message in table


@pytest.mark.parametrize(("blamed", "name"), [("bpm", "tempas"), (None, None)])
def test_json_names_the_filter_only_when_songs_are_missing(blamed, name):
    # Arrange
    partial = SearchResult(items=[], is_partial=True, most_restricting_filter=blamed)
    full = SearchResult(items=[], is_partial=False)

    # Act & Assert
    assert json.loads(format_json(partial))["labiausiai_ribojes_filtras"] == name
    assert "labiausiai_ribojes_filtras" not in json.loads(format_json(full))

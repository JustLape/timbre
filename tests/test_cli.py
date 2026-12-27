"""The command line: its arguments, what it prints and its exit codes."""

import io
import json
import runpy

import pytest

from tests.conftest import build_track, make_entry, unit_vector_with_cosine, write_catalog
from timbre.cli import (
    FILTER_NAMES,
    build_parser,
    format_json,
    format_table,
    main,
    parse_weights,
)
from timbre.domain.errors import ErrorCode, TimbreError
from timbre.domain.models import ResultItem, SearchResult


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


@pytest.mark.parametrize(
    ("text", "reason"),
    [
        ("vector", "netinkamas svorio įrašas 'vector'; formatas: vardas=skaičius"),
        ("vector=0.7,tempo=many", "svoris 'tempo' nėra skaičius: 'many'"),
        ("vector=0.7=0.1", "svoris 'vector' nėra skaičius: '0.7=0.1'"),
        ("vector=0.7,vector=0.1", "svoris 'vector' nurodytas du kartus"),
        (",,", "svorių sąrašas tuščias"),
    ],
)
def test_reason_says_what_is_wrong_with_the_weights(text, reason):
    # Act & Assert
    with pytest.raises(TimbreError) as info:
        parse_weights(text)
    assert info.value.message == reason


def test_extra_comma_between_weights_does_not_matter():
    # Act & Assert
    assert parse_weights("vector=0.7,,tempo=0.1,") == {"vector": 0.7, "tempo": 0.1}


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


def test_song_must_be_named_by_id_or_title():
    # Act & Assert
    with pytest.raises(SystemExit) as info:
        main(["--tenant", "t-77"])
    assert info.value.code == 2


def test_empty_weights_are_not_the_default_ones(capsys):
    # Act
    exit_code = main(["--song-id", "s-1", "--tenant", "t-77", "--weights", ""])

    # Assert
    assert exit_code == 1
    assert capsys.readouterr().err.startswith("[NETINKAMAS_SVORIS] ")


@pytest.mark.parametrize(
    ("arguments", "reason"),
    [
        # An artist only narrows a title.
        (["--artist", "Kepler Grove"], "error: --artist tinka tik kartu su --title"),
        # After a removal there are no results to print.
        (["--remove", "--json"], "error: --json tinka tik paieškai, o --remove šalina dainą"),
        # A shortened name could remove a song by accident.
        (["--rem"], "--rem"),
    ],
)
def test_arguments_that_would_be_ignored_or_guessed_are_refused(arguments, reason, capsys):
    # Act
    with pytest.raises(SystemExit) as info:
        main(["--song-id", "s-1", "--tenant", "t-77", *arguments])

    # Assert: the last line is the reason, the lines above it are the usage
    assert info.value.code == 2
    assert capsys.readouterr().err.splitlines()[-1].endswith(reason)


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


@pytest.mark.parametrize(
    ("skipped", "lines", "last_line"), [(10, 11, "  s-09"), (12, 12, "  … ir dar 2")]
)
def test_long_list_of_skipped_songs_is_cut(tmp_path, capsys, skipped, lines, last_line):
    # Arrange: for example, the whole file was made by a model that the program does not know
    entries = [make_entry(f"s-{i:02}", vector=[1.0]) for i in range(skipped)]
    path = write_catalog(tmp_path, [make_entry("q"), *entries])

    # Act
    main(["--song-id", "q", "--tenant", "t-77", "--catalog", str(path)])

    # Assert: the number of songs, then ten of them, then how many are not shown
    printed = capsys.readouterr().err.splitlines()
    assert printed[0].endswith(f": {skipped}")
    assert len(printed) == lines
    assert printed[-1].split(" – ")[0] == last_line  # a reason follows the id of a song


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
        ("key", "Rezultatų mažiau nei prašyta; labiausiai apribojo filtras: tonacija"),
        (
            "instrumental",
            "Rezultatų mažiau nei prašyta; labiausiai apribojo filtras: instrumentinės",
        ),
        (
            None,
            "Rezultatų mažiau nei prašyta, bet ne dėl filtrų: lyginama iki 200 panašiausių dainų, "
            "o dublikatai ir to paties atlikėjo dainos atmetamos",
        ),
    ],
)
def test_table_says_why_there_are_fewer_songs(blamed, message):
    # Act
    table = format_table(SearchResult(items=[], is_partial=True, most_restricting_filter=blamed))

    # Assert: it stands alone, with an empty line above it
    lines = table.splitlines()
    assert lines[lines.index(message) - 1] == ""


@pytest.mark.parametrize(("blamed", "name"), [("bpm", "tempas"), (None, None)])
def test_json_names_the_filter_only_when_songs_are_missing(blamed, name):
    # Arrange
    partial = SearchResult(items=[], is_partial=True, most_restricting_filter=blamed)
    full = SearchResult(items=[], is_partial=False)

    # Act & Assert
    assert json.loads(format_json(partial))["labiausiai_ribojes_filtras"] == name
    assert "labiausiai_ribojes_filtras" not in json.loads(format_json(full))


# --- The whole program ----------------------------------------------------------------------------


@pytest.fixture
def three_songs(tmp_path) -> list[str]:
    """Arguments that choose a small catalog: a query of t-77 and two shared songs.

    "Alike" sounds like the query, "Quick" does not, but its tempo is closer by one. So "Quick" wins
    only when nothing but the tempo counts, whatever the default weights are.
    """
    far, near = unit_vector_with_cosine(0.1, axis=1), unit_vector_with_cosine(0.9, axis=2)
    entries = [
        {**make_entry("q", "t-77", vector=list(unit_vector_with_cosine(1.0))), "title": "Mine"},
        {**make_entry("s-1", vector=list(far)), "title": "Quick"},
        {**make_entry("s-2", vector=list(near), bpm=125.0), "title": "Alike"},
    ]
    return ["--tenant", "t-77", "--catalog", str(write_catalog(tmp_path, entries))]


def titles_in(output: str) -> list[str]:
    return [song["daina"] for song in json.loads(output)["rezultatai"]]


@pytest.mark.parametrize(
    ("arguments", "expected"),
    [
        (["--song-id", "q"], ["Alike", "Quick"]),
        (["--title", "mine"], ["Alike", "Quick"]),
        (["--title", "mine", "--artist", "artist q"], ["Alike", "Quick"]),
        (["--song-id", "q", "--weights", "tempo=1"], ["Quick", "Alike"]),
        (["--song-id", "q", "--limit", "1"], ["Alike"]),
    ],
)
def test_arguments_reach_the_search(three_songs, capsys, arguments, expected):
    # Act
    exit_code = main([*arguments, "--json", *three_songs])

    # Assert
    assert exit_code == 0
    assert titles_in(capsys.readouterr().out) == expected


def test_artist_limit_reaches_the_search(tmp_path, capsys):
    # Arrange: two songs by one artist
    entries = [
        {**make_entry(f"s-{axis}", vector=list(unit_vector_with_cosine(0.8, axis))), "artist": "X"}
        for axis in (1, 2)
    ]
    entries.append(make_entry("q", vector=list(unit_vector_with_cosine(1.0))))
    arguments = ["--song-id", "q", "--tenant", "t-77", "--json"]
    arguments += ["--catalog", str(write_catalog(tmp_path, entries))]

    # Act
    main(arguments)
    by_default = titles_in(capsys.readouterr().out)
    main([*arguments, "--artist-limit", "2"])
    two_allowed = titles_in(capsys.readouterr().out)

    # Assert
    assert (len(by_default), len(two_allowed)) == (1, 2)


def test_song_is_removed_from_the_file(three_songs, capsys):
    # Act
    first = main(["--song-id", "q", "--remove", *three_songs])
    second = main(["--song-id", "q", "--remove", *three_songs])

    # Assert
    printed = capsys.readouterr()
    assert (first, printed.out) == (0, "Daina q pašalinta iš kliento t-77 katalogo.\n")
    assert (second, printed.err) == (1, "[DAINA_NERASTA] dainos 'q' kliento 't-77' kataloge nėra\n")


def test_file_that_cannot_be_read_is_one_line_with_a_code(three_songs, capsys, monkeypatch):
    # Arrange: for example, another program has locked the file
    def refuse(*args, **kwargs):
        raise PermissionError("locked")

    monkeypatch.setattr("pathlib.Path.read_text", refuse)

    # Act
    exit_code = main(["--song-id", "q", *three_songs])

    # Assert
    assert (exit_code, capsys.readouterr().err) == (1, "[KATALOGO_KLAIDA] locked\n")


def test_table_shows_every_part_of_the_result():
    # Arrange: a title and an artist that are too long, and a song without a key
    long = build_track("a", title="T" * 30, artist="A" * 30, bpm=124.0, key="8A")
    short = build_track("b", title="Home", artist="Me", bpm=62.5, key="")
    result = SearchResult(
        items=[
            ResultItem(long, 0.9077, {}, ["abi instrumentinės", "124 ir 126 BPM"]),
            ResultItem(short, 0.5, {}, ["tonacijos dera"]),
        ],
        is_partial=False,
        removal_counts={"duplicates": 1, "artist_limit": 83, "diversity": 107},
    )

    # Act
    lines = format_table(result).splitlines()

    # Assert
    assert lines == [
        " #  Daina                    Atlikėjas           Balas    BPM  Ton.  Kodėl",
        "-" * 110,
        f" 1. {'T' * 24} {'A' * 18}  0.908  124.0    8A  abi instrumentinės; 124 ir 126 BPM",
        " 2. Home                     Me                  0.500   62.5     -  tonacijos dera",
        "",
        "Pašalinta: dublikatų 1, pagal atlikėjo limitą 83; neįtilpo į prašytą kiekį 107",
    ]


def test_empty_result_is_said_in_words():
    # Act
    lines = format_table(SearchResult(items=[], is_partial=False)).splitlines()

    # Assert: the first two lines are the names of the columns
    assert lines[2:] == [
        "    (nė vienos dainos neatitiko užklausos)",
        "",
        "Pašalinta: dublikatų 0, pagal atlikėjo limitą 0; neįtilpo į prašytą kiekį 0",
    ]


def test_real_catalog_gives_the_scores_of_the_document(capsys):
    # Arrange: the weights are written here, so a sixth criterion will not change these scores
    weights = "vector=0.7,tempo=0.1,key=0.05,loudness=0.05,mood=0.1"
    query = ["--song-id", "t-0000", "--tenant", "bendras", "--weights", weights]

    # Act
    exit_code = main([*query, "--limit", "2", "--json"])

    # Assert
    songs = json.loads(capsys.readouterr().out)["rezultatai"]
    assert exit_code == 0
    # In the document "Copper Dust" is second, because there "Slow Tide" is more like "Nightfield".
    assert [(song["daina"], song["balas"]) for song in songs] == [
        ("Nightfield", 0.908),
        ("Slow Tide", 0.877),
    ]


def test_program_starts_as_a_module_and_prints_utf8(three_songs, monkeypatch):
    # Arrange: a console with an old encoding that has no Lithuanian letters
    console = io.TextIOWrapper(io.BytesIO(), encoding="cp1252")
    monkeypatch.setattr("sys.stdout", console)
    monkeypatch.setattr("sys.argv", ["timbre", "--song-id", "q", *three_songs])

    # Act
    with pytest.raises(SystemExit) as info:
        runpy.run_module("timbre", run_name="__main__")

    # Assert
    console.flush()
    assert info.value.code == 0
    assert "Atlikėjas" in console.buffer.getvalue().decode("utf-8")

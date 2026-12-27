"""Values that change only with the author's consent.

The numbers are approved in the stage I document. The words are in documents that are already handed
in, so users and the teacher expect them. If a change to the code moves one of them, a test here
fails and the change cannot go unnoticed.
"""

import json

import pytest

from tests.conftest import DOCUMENT_WEIGHTS, build_track
from timbre.cli import build_parser, format_json
from timbre.domain import constants
from timbre.domain.errors import ErrorCode
from timbre.domain.models import ResultItem, SearchResult
from timbre.domain.scoring import DEFAULT_WEIGHTS


@pytest.mark.parametrize(
    ("name", "approved"),
    [
        ("POOL_SIZE", 200),
        ("DEFAULT_LIMIT", 10),
        ("DEFAULT_ARTIST_LIMIT", 1),
        ("MIN_EXPLANATIONS", 2),
        ("TEMPO_SIGMA", 6.0),
        ("LOUDNESS_SCALE", 6.0),
        ("KEY_MAX_STEPS", 4.0),
        ("DUPLICATE_COSINE", 0.98),
        ("MMR_RELEVANCE", 0.7),
        ("MMR_PENALTY", 0.3),
        ("SHARED_CATALOG", "bendras"),
    ],
)
def test_constant_is_the_one_in_the_document(name, approved):
    # Assert
    assert getattr(constants, name) == approved


@pytest.mark.parametrize(("criterion", "approved"), DOCUMENT_WEIGHTS.items())
def test_default_weight_is_the_one_in_the_document(criterion, approved):
    # Assert: a new criterion may be added, these five keep their weights
    assert DEFAULT_WEIGHTS[criterion] == approved


@pytest.mark.parametrize(
    ("code", "text"),
    [
        (ErrorCode.TRACK_NOT_FOUND, "DAINA_NERASTA"),
        (ErrorCode.ZERO_WEIGHTS, "NULINIAI_SVORIAI"),
        (ErrorCode.INVALID_WEIGHT, "NETINKAMAS_SVORIS"),
        (ErrorCode.INVALID_FILTER, "NETINKAMAS_FILTRAS"),
        (ErrorCode.CATALOG_ERROR, "KATALOGO_KLAIDA"),
        (ErrorCode.SEVERAL_TRACKS, "KELIOS_DAINOS"),
    ],
)
def test_error_code_is_shown_under_its_lithuanian_name(code, text):
    # Assert
    assert code.value == text


def test_json_output_has_the_form_of_the_document():
    # Arrange
    item = ResultItem(
        track=build_track("t-0001", title="Nightfield", artist="Kepler Grove", bpm=126.0),
        total_score=0.90812,
        criterion_scores={},
        explanations=["124 ir 126 BPM", "abi instrumentinės"],
    )

    # Act
    output = format_json(SearchResult(items=[item], is_partial=False))

    # Assert: one field per line, and Lithuanian letters are not turned into codes
    assert '      "atlikėjas": "Kepler Grove",' in output.splitlines()
    assert json.loads(output) == {
        "rezultatai": [
            {
                "daina": "Nightfield",
                "atlikėjas": "Kepler Grove",
                "balas": 0.908,
                "tempas": 126.0,
                "tonacija": "8A",
                "kodėl": ["124 ir 126 BPM", "abi instrumentinės"],
            }
        ],
        "dalinis_rezultatas": False,
    }


def test_arguments_from_the_handed_in_readme_are_accepted():
    # Arrange
    everything = (
        "--title Nightfield --artist Kepler --tenant t-77 --limit 5 --artist-limit 2 "
        "--bpm-min 118 --bpm-max 130 --instrumental-only --weights vector=1 "
        "--catalog file.json --json"
    )

    # Act
    by_title = build_parser().parse_args(everything.split())
    by_id = build_parser().parse_args(["--song-id", "t-2000", "--tenant", "t-77", "--remove"])

    # Assert
    assert (by_title.title, by_title.artist_limit, by_title.bpm_max) == ("Nightfield", 2, 130.0)
    assert (by_id.song_id, by_id.tenant, by_id.remove) == ("t-2000", "t-77", True)

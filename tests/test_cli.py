"""The arguments of the command line."""

import pytest

from timbre.cli import FILTER_NAMES, build_parser, parse_weights
from timbre.domain.errors import ErrorCode, TimbreError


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
    assert set(FILTER_NAMES) == {"bpm", "instrumental"}

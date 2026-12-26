"""Every text with a value in it, the way a user sees it.

A changed text must be changed here too. So no text changes by accident.
"""

import pytest

from timbre.domain import messages


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (messages.ZERO_WEIGHTS, "svorių suma lygi nuliui, eilė būtų atsitiktinė"),
        (messages.track_not_found("s-1", "t-77"), "dainos 's-1' kliento 't-77' kataloge nėra"),
        (
            messages.shared_track_stays("s-1"),
            "daina 's-1' yra bendrame kataloge, o jis tik skaitomas",
        ),
        (
            messages.title_not_found("Home", None, "t-77"),
            "dainos 'Home' kliento 't-77' kataloge nėra",
        ),
        (
            messages.title_not_found("Home", "Edward", "t-77"),
            "dainos 'Home' (Edward) kliento 't-77' kataloge nėra",
        ),
        (
            messages.unknown_criterion("energy", "key, tempo"),
            "nežinomas kriterijus 'energy'; galimi: key, tempo",
        ),
        (messages.weight_out_of_range("tempo", 1.5), "svoris 'tempo' = 1.5, leistina tik [0; 1]"),
        (messages.limit_too_small(0), "rezultatų kiekis turi būti didesnis už nulį, gauta 0"),
        (
            messages.artist_limit_too_small(0),
            "dainų iš to paties atlikėjo turi būti bent viena, gauta 0",
        ),
        (
            messages.tempo_limit_not_a_number(float("nan")),
            "tempo riba turi būti skaičius, gauta nan",
        ),
        (messages.empty_tempo_range(130.0, 120.0), "tempo intervalas tuščias: 130.0 > 120.0"),
        (
            messages.unknown_key("13A"),
            "tonacija '13A' neatpažinta; tinka nuo 1A iki 12A ir nuo 1B iki 12B",
        ),
        (
            messages.catalog_not_found("a.json"),
            "katalogo failas nerastas: a.json. "
            "Sugeneruokite jį komanda: python scripts/seed_catalog.py",
        ),
        (
            messages.catalog_damaged("a.json", messages.NO_TRACKS),
            "katalogo failas a.json netinkamas: nėra dainų sąrašo „tracks“",
        ),
        (messages.wrong_file_format(ValueError("line 1")), "tai ne UTF-8 koduotės JSON (line 1)"),
    ],
)
def test_error(text, expected):
    # Assert
    assert text == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (messages.missing_field("bpm"), "nėra lauko bpm"),
        (messages.wrong_field("bpm", "fast"), "netinkama lauko bpm reikšmė: 'fast'"),
        (
            messages.unknown_feature_set("v9", "synthetic-v1"),
            "nežinomas feature_set 'v9'; galimi: synthetic-v1",
        ),
        (messages.wrong_vector_length(3, 256), "vektoriaus ilgis 3, turi būti 256"),
        (
            messages.vector_value_not_a_number(200, float("inf")),
            "vektoriaus reikšmė 200 nėra skaičius: inf",
        ),
        (
            messages.vector_not_normalized(3.0),
            "vektorius nenormalizuotas: jo norma 3.000, turi būti 1",
        ),
        (
            messages.tempo_out_of_range(-5.0, 1000.0),
            "tempas -5.0, turi būti daugiau už 0 ir ne daugiau kaip 1000",
        ),
        (messages.key_confidence_out_of_range(7.0), "key_confidence 7.0 už intervalo [0; 1]"),
        (messages.loudness_not_a_number(float("nan")), "garsumas nan, turi būti skaičius"),
        (messages.mood_out_of_range("dark", 7.0), "nuotaika 'dark' = 7.0, leistina tik [0; 1]"),
        (
            messages.extra_not_a_number("energy", float("inf")),
            "extra 'energy' = inf, turi būti skaičius",
        ),
    ],
)
def test_reason_to_skip_a_song(text, expected):
    # Assert
    assert text == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (messages.close_tempo(124.0, 126.0), "124 ir 126 BPM"),
        (messages.doubled_tempo(124.0, 62.0), "124 ir 62 BPM - tas pats tempas dvigubai"),
        (messages.overall_score(0.876), "bendras balas 0,88"),
        (messages.criterion_score("vector", 0.876), "skambėjimo panašumas 0,88"),
        (messages.criterion_score("tempo", 0.0), "tempo sutapimas 0,00"),
        (messages.criterion_score("key", 1.0), "tonacijų dermė 1,00"),
        (messages.criterion_score("loudness", 0.5), "garsumo artumas 0,50"),
        (messages.criterion_score("mood", 0.5), "nuotaikos artumas 0,50"),
        (messages.criterion_score("energy", 0.5), "energy 0,50"),
    ],
)
def test_explanation(text, expected):
    # Assert
    assert text == expected

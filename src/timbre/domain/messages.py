"""Lithuanian texts that users read. Texts of the command line itself are in `cli.py`.

The rest of the code is English. A text that needs values is a function, so the type check notices
a missing value before a user does.
"""

# --- Errors ---------------------------------------------------------------------------------------

ZERO_WEIGHTS = "svorių suma lygi nuliui, eilė būtų atsitiktinė"
NO_TRACKS = "nėra dainų sąrašo „tracks“"


def track_not_found(song_id: str, tenant_id: str) -> str:
    return f"dainos {song_id!r} kliento {tenant_id!r} kataloge nėra"


def shared_track_stays(song_id: str) -> str:
    return f"daina {song_id!r} yra bendrame kataloge, o jis tik skaitomas"


def title_not_found(title: str, artist: str | None, tenant_id: str) -> str:
    song = repr(title) if artist is None else f"{title!r} ({artist})"
    return f"dainos {song} kliento {tenant_id!r} kataloge nėra"


def unknown_criterion(name: str, known: str) -> str:
    return f"nežinomas kriterijus {name!r}; galimi: {known}"


def weight_out_of_range(name: str, weight: float) -> str:
    return f"svoris {name!r} = {weight}, leistina tik [0; 1]"


def limit_too_small(limit: int) -> str:
    return f"rezultatų kiekis turi būti didesnis už nulį, gauta {limit}"


def artist_limit_too_small(artist_limit: int) -> str:
    return f"dainų iš to paties atlikėjo turi būti bent viena, gauta {artist_limit}"


def tempo_limit_not_a_number(value: float) -> str:
    return f"tempo riba turi būti skaičius, gauta {value}"


def empty_tempo_range(bpm_min: float, bpm_max: float) -> str:
    return f"tempo intervalas tuščias: {bpm_min} > {bpm_max}"


def unknown_key(key: str) -> str:
    return f"tonacija {key!r} neatpažinta; tinka nuo 1A iki 12A ir nuo 1B iki 12B"


def catalog_not_found(path: object) -> str:
    return (
        f"katalogo failas nerastas: {path}. "
        f"Sugeneruokite jį komanda: python scripts/seed_catalog.py"
    )


def catalog_damaged(path: object, reason: str) -> str:
    return f"katalogo failas {path} netinkamas: {reason}"


def wrong_file_format(error: ValueError) -> str:
    return f"tai ne UTF-8 koduotės JSON ({error})"


# --- Why a song cannot be used --------------------------------------------------------------------

REPEATED_ID = "toks id šiame kataloge jau yra"


def missing_field(name: str) -> str:
    return f"nėra lauko {name}"


def wrong_field(name: str, value: object) -> str:
    """Only the start of the value: a whole vector would fill the screen."""
    return f"netinkama lauko {name} reikšmė: {value!r:.40}"


def unknown_feature_set(name: str, known: str) -> str:
    return f"nežinomas feature_set {name!r}; galimi: {known}"


def wrong_vector_length(length: int, expected: int) -> str:
    return f"vektoriaus ilgis {length}, turi būti {expected}"


def vector_value_not_a_number(position: int, value: float) -> str:
    return f"vektoriaus reikšmė {position} nėra skaičius: {value!r}"


def vector_not_normalized(length: float) -> str:
    return f"vektorius nenormalizuotas: jo norma {length:.3f}, turi būti 1"


def tempo_out_of_range(bpm: float, maximum: float) -> str:
    return f"tempas {bpm}, turi būti daugiau už 0 ir ne daugiau kaip {maximum:.0f}"


def key_confidence_out_of_range(value: float) -> str:
    return f"key_confidence {value} už intervalo [0; 1]"


def loudness_not_a_number(value: float) -> str:
    return f"garsumas {value}, turi būti skaičius"


def mood_out_of_range(name: str, value: float) -> str:
    return f"nuotaika {name!r} = {value}, leistina tik [0; 1]"


def extra_not_a_number(name: str, value: float) -> str:
    return f"extra {name!r} = {value}, turi būti skaičius"


# --- Why a song is in the results -----------------------------------------------------------------

BOTH_INSTRUMENTAL = "abi instrumentinės"
SIMILAR_MOOD = "panaši nuotaika"
KEYS_MATCH = "tonacijos dera"
SIMILAR_LOUDNESS = "panašus garsumas"
SIMILAR_SOUND = "labai panašus skambėjimas"

CRITERION_NAMES = {
    "vector": "skambėjimo panašumas",
    "tempo": "tempo sutapimas",
    "key": "tonacijų dermė",
    "loudness": "garsumo artumas",
    "mood": "nuotaikos artumas",
}


def close_tempo(first: float, second: float) -> str:
    return f"{_tempo(first)} ir {_tempo(second)} BPM"


def doubled_tempo(first: float, second: float) -> str:
    return f"{close_tempo(first, second)} - tas pats tempas dvigubai"


def overall_score(score: float) -> str:
    return f"bendras balas {_score(score)}"


def criterion_score(name: str, score: float) -> str:
    """A criterion without a Lithuanian name is shown under its own one."""
    return f"{CRITERION_NAMES.get(name, name)} {_score(score)}"


def _tempo(value: float) -> str:
    """124.0 -> "124", 123.5 -> "123,5": Lithuanian writes decimals with a comma."""
    return f"{value:.1f}".removesuffix(".0").replace(".", ",")


def _score(value: float) -> str:
    return f"{value:.2f}".replace(".", ",")

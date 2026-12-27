"""The data that modules pass to each other. A field cannot be replaced after it is created."""

import math
from dataclasses import dataclass, field

from . import messages
from .constants import MAX_BPM, UNIT_LENGTH_TOLERANCE, VECTOR_SIZES


@dataclass(frozen=True)
class Features:
    """What a song sounds like, in numbers.

    Bad numbers raise `ValueError`, not `TimbreError`: the data is wrong, not the user. A single NaN
    ("not a number") would ruin the order of all results, so such a song must not get in.
    """

    vector: tuple[float, ...]  # the sum of the squares is 1
    bpm: float
    key: str  # Camelot, for example "8A"; anything else means an unknown key
    key_confidence: float  # from 0 to 1
    loudness_lufs: float  # -6 is louder than -12
    moods: dict[str, float]  # {"instrumental": 0.93, "dark": 0.71}
    feature_set: str = "synthetic-v1"  # the model that made the vector, one of VECTOR_SIZES
    # Any other measurements, by name. A new criterion can use one without a new field here.
    extra: dict[str, float] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.feature_set not in VECTOR_SIZES:
            known = ", ".join(sorted(VECTOR_SIZES))
            raise ValueError(messages.unknown_feature_set(self.feature_set, known))
        expected = VECTOR_SIZES[self.feature_set]
        if len(self.vector) != expected:
            raise ValueError(messages.wrong_vector_size(len(self.vector), expected))
        for i, x in enumerate(self.vector):
            if not math.isfinite(x):
                raise ValueError(messages.vector_value_not_a_number(i, x))
        length = math.sqrt(sum(x * x for x in self.vector))
        if abs(length - 1.0) > UNIT_LENGTH_TOLERANCE:
            raise ValueError(messages.vector_not_normalized(length))
        # NaN is not greater, less or equal to anything, so these checks refuse it too.
        if not 0.0 < self.bpm <= MAX_BPM:
            raise ValueError(messages.tempo_out_of_range(self.bpm, MAX_BPM))
        if not 0.0 <= self.key_confidence <= 1.0:
            raise ValueError(messages.key_confidence_out_of_range(self.key_confidence))
        if not math.isfinite(self.loudness_lufs):
            raise ValueError(messages.loudness_not_a_number(self.loudness_lufs))
        for name, value in self.moods.items():
            if not 0.0 <= value <= 1.0:
                raise ValueError(messages.mood_out_of_range(name, value))
        for name, value in self.extra.items():
            if not math.isfinite(value):
                raise ValueError(messages.extra_not_a_number(name, value))


@dataclass(frozen=True)
class Track:
    song_id: str
    tenant_id: str  # the tenant that uploaded the song, or SHARED_CATALOG
    title: str
    artist: str
    features: Features

    def __post_init__(self) -> None:
        """A song without an owner is refused: nobody would know who may see it."""
        if not self.song_id.strip():
            raise ValueError(messages.missing_field("song_id"))
        if not self.tenant_id.strip():
            raise ValueError(messages.missing_field("tenant_id"))

    @property
    def identity(self) -> tuple[str, str]:
        """The owner and the id. The id alone is not enough: two owners may use the same one."""
        return self.tenant_id, self.song_id


@dataclass(frozen=True)
class FilterSpec:
    bpm_min: float | None = None
    bpm_max: float | None = None
    instrumental_only: bool = False
    key: str | None = None  # Camelot, for example "8A"


@dataclass(frozen=True)
class CandidatePool:
    candidates: list[Track]
    # Songs that could be results if there were no filters. Only this number tells whether a filter
    # removed anything, so a catalog has to give it.
    visible_count: int
    survivors_per_filter: dict[str, int]  # songs that pass this filter when it is the only one
    by_query_artist: int  # songs that pass the filters but are by the query's artist


@dataclass(frozen=True)
class ScoredTrack:
    track: Track
    total_score: float
    criterion_scores: dict[str, float]


@dataclass(frozen=True)
class ResultItem:
    track: Track
    total_score: float
    criterion_scores: dict[str, float]
    explanations: list[str]


@dataclass(frozen=True)
class SearchResult:
    items: list[ResultItem]
    is_partial: bool  # fewer songs than asked for
    most_restricting_filter: str | None = None  # None if no filter is to blame
    removal_counts: dict[str, int] = field(default_factory=dict)

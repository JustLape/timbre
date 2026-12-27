"""Songs and catalogs that several test files use.

The query Q and the candidates K1 to K6 are the example of the stage I document.
"""

import json
import math
from pathlib import Path

import pytest

from timbre.domain.constants import (
    MOOD_DARK,
    MOOD_INSTRUMENTAL,
    SHARED_CATALOG,
    VECTOR_DIM,
    VECTOR_SIZES,
)
from timbre.domain.models import Features, ScoredTrack, Track
from timbre.domain.scoring import DEFAULT_STRATEGIES, score_all

# From the stage I document.
DOCUMENT_WEIGHTS = {
    "vector": 0.70,
    "tempo": 0.10,
    "key": 0.05,
    "loudness": 0.05,
    "mood": 0.10,
}

# Id, title, artist, cosine to the query, bpm, key, key confidence, loudness, instrumental, dark.
DOCUMENT_ROWS = (
    ("K1", "Nightfield", "Kepler Grove", 0.91, 126.0, "8A", 0.88, -7.5, 0.88, 0.69),
    ("K2", "Nightfield (Remix)", "Kepler Grove", 0.90, 126.0, "8A", 0.86, -7.4, 0.87, 0.70),
    ("K3", "Drift Layer", "Kepler Grove", 0.89, 122.0, "9A", 0.77, -8.8, 0.90, 0.66),
    ("K4", "Slow Tide", "Mara Vale", 0.86, 62.0, "8A", 0.75, -9.0, 0.95, 0.60),
    ("K5", "Copper Dust", "Juno Reef", 0.88, 138.0, "3B", 0.60, -6.0, 0.40, 0.80),
    ("K6", "Inner Field", "A-1021", 0.94, 124.0, "8A", 0.80, -8.0, 0.92, 0.72),
)

# How similar the candidates are to each other, as given in the document. No vectors can give 0.55:
# K1 and K5 are both too close to the query for that. So a test gives these numbers to a rule
# directly, and a full search over the same songs has another order.
DOCUMENT_PAIRWISE = {
    ("K1", "K2"): 0.99,
    ("K1", "K4"): 0.95,
    ("K1", "K5"): 0.55,
}


def unit_vector_with_cosine(target: float, axis: int = 1) -> tuple[float, ...]:
    """Return a vector of length 1 whose cosine with the query is `target`.

    The query points along the first axis: (1, 0, 0, ...). The rest of the length goes to `axis`.
    Give every song its own one: two songs on the same axis can be close enough for duplicates.
    """
    values = [0.0] * VECTOR_DIM
    values[0] = target
    values[axis] = math.sqrt(1.0 - target * target)
    return tuple(values)


def build_features(
    *,
    cosine_to_query: float = 1.0,
    axis: int = 1,
    bpm: float = 124.0,
    key: str = "8A",
    key_confidence: float = 0.81,
    loudness_lufs: float = -8.2,
    moods: dict[str, float] | None = None,
) -> Features:
    """The features of the document's query, except the ones that are given."""
    return Features(
        vector=unit_vector_with_cosine(cosine_to_query, axis),
        bpm=bpm,
        key=key,
        key_confidence=key_confidence,
        loudness_lufs=loudness_lufs,
        moods={MOOD_INSTRUMENTAL: 0.93, MOOD_DARK: 0.71} if moods is None else moods,
    )


def build_track(
    song_id: str,
    *,
    title: str = "Song",
    artist: str = "Artist",
    tenant_id: str = SHARED_CATALOG,
    features: Features | None = None,
    **feature_kwargs: object,
) -> Track:
    """A song in the shared catalog. An upload needs a `tenant_id`.

    A result needs a `cosine_to_query`: without it the song has the vector of the query and is
    removed as its copy.
    """
    return Track(
        song_id=song_id,
        tenant_id=tenant_id,
        title=title,
        artist=artist,
        features=features if features is not None else build_features(**feature_kwargs),  # type: ignore[arg-type]
    )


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


def sort_scored(scored: list[ScoredTrack]) -> list[ScoredTrack]:
    """From the best score to the worst, equal ones by id."""
    return sorted(scored, key=lambda s: (-s.total_score, s.track.song_id))


@pytest.fixture
def document_query() -> Track:
    """The query of the document: 124 BPM, 8A (0.81), -8.2 LUFS, artist A-1021."""
    return build_track("Q", title="Query", artist="A-1021")


@pytest.fixture
def document_candidates() -> list[Track]:
    """The six candidates of the document."""
    return [
        build_track(
            song_id,
            title=title,
            artist=artist,
            features=build_features(
                cosine_to_query=cosine_to_query,
                axis=axis,
                bpm=bpm,
                key=key,
                key_confidence=key_confidence,
                loudness_lufs=loudness_lufs,
                moods={MOOD_INSTRUMENTAL: instrumental, MOOD_DARK: dark},
            ),
        )
        for axis, (
            song_id,
            title,
            artist,
            cosine_to_query,
            bpm,
            key,
            key_confidence,
            loudness_lufs,
            instrumental,
            dark,
        ) in enumerate(DOCUMENT_ROWS, start=1)
    ]


@pytest.fixture
def document_scored(document_query: Track, document_candidates: list[Track]) -> list[ScoredTrack]:
    """The candidates of the document with scores, from the best."""
    scored = score_all(document_query, document_candidates, DOCUMENT_WEIGHTS, DEFAULT_STRATEGIES)
    return sort_scored(scored)


@pytest.fixture
def document_pairwise() -> dict[tuple[str, str], float]:
    """How similar the candidates of the document are to each other."""
    return dict(DOCUMENT_PAIRWISE)


@pytest.fixture
def filter_catalog_tracks() -> list[Track]:
    """A query and 10 songs. Four of them pass the tempo filter 121 to 123.

    The songs that fail are closer to the query. No titles or artists repeat, so neither duplicates
    nor the artist limit remove anything.
    """
    tracks = [build_track("Q", title="Query", artist="A-1021", axis=1)]
    for index in range(4):
        tracks.append(
            build_track(
                f"P{index}",
                title=f"Passes {index}",
                artist=f"Artist P{index}",
                features=build_features(
                    cosine_to_query=0.80 - index * 0.01,
                    axis=2 + index,
                    bpm=122.0,
                ),
            )
        )
    for index in range(6):
        tracks.append(
            build_track(
                f"N{index}",
                title=f"Fails {index}",
                artist=f"Artist N{index}",
                features=build_features(
                    cosine_to_query=0.95 - index * 0.01,
                    axis=10 + index,
                    bpm=100.0,
                ),
            )
        )
    return tracks


@pytest.fixture
def catalog_with_two_tenants() -> list[Track]:
    """A shared catalog and the uploads of two tenants.

    bendras  s-900 to s-903
    t-77     s-100, s-200 to s-202
    t-88     the same ids and s-999, which t-77 does not have
    """
    tracks: list[Track] = [
        build_track(
            f"s-{900 + index}",
            title=f"Shared song {index}",
            artist=f"Shared artist {index}",
            features=build_features(cosine_to_query=0.90 - index * 0.05, axis=40 + index),
        )
        for index in range(4)
    ]

    for tenant, prefix, axis_base in (("t-77", "A", 1), ("t-88", "B", 20)):
        tracks.append(
            build_track(
                "s-100",
                title=f"Query {prefix}",
                artist=f"{prefix} artist 0",
                tenant_id=tenant,
                axis=axis_base,
            )
        )
        for index in range(3):
            tracks.append(
                build_track(
                    f"s-{200 + index}",
                    title=f"{prefix} song {index}",
                    artist=f"{prefix} artist {index + 1}",
                    tenant_id=tenant,
                    features=build_features(
                        cosine_to_query=0.90 - index * 0.05,
                        axis=axis_base + 1 + index,
                    ),
                )
            )
    tracks.append(
        build_track(
            "s-999",
            title="Only t-88 has this",
            artist="B artist 9",
            tenant_id="t-88",
            features=build_features(cosine_to_query=0.92, axis=30),
        )
    )
    return tracks


@pytest.fixture
def scored_factory():
    """Return a function that makes a song with a given score."""

    def make(
        song_id: str,
        total_score: float,
        *,
        title: str = "Song",
        artist: str = "Artist",
        tenant_id: str = SHARED_CATALOG,
    ) -> ScoredTrack:
        return ScoredTrack(
            track=build_track(song_id, title=title, artist=artist, tenant_id=tenant_id),
            total_score=total_score,
            criterion_scores={},
        )

    return make


@pytest.fixture
def second_model(monkeypatch) -> str:
    """Another model, known only during the test. Its vectors have 3 numbers."""
    monkeypatch.setitem(VECTOR_SIZES, "other-v1", 3)
    return "other-v1"

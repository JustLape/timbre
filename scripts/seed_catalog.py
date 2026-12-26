"""Create `data/catalog.json` with invented songs: `python scripts/seed_catalog.py`.

The numbers come from a fixed seed, so every run writes the same file. They are not measured from
sound; only the formulas that compare them are real.

The query points along the first axis. The vector of every other song has two parts, which gives it
exactly the similarity to the query that it needs:

    vector = cos * first axis + sin * a direction perpendicular to it

Every song has its own perpendicular direction. With a common one, the songs would be almost equal
to each other and the duplicate rule would remove them all.
"""

import json
import math
import random
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from timbre.domain.constants import (  # noqa: E402
    MOOD_DARK,
    MOOD_INSTRUMENTAL,
    SHARED_CATALOG,
    VECTOR_DIM,
)

SEED = 20261113
FEATURE_SET = "synthetic-v1"
OUTPUT_PATH = PROJECT_ROOT / "data" / "catalog.json"

CAMELOT_KEYS = [f"{number}{letter}" for letter in ("A", "B") for number in range(1, 13)]

# The example of the stage I document: id, title, artist, cosine to the query, bpm, key, key
# confidence, loudness, instrumental, dark.
DOCUMENT_TRACKS = (
    ("t-0001", "Nightfield", "Kepler Grove", 0.91, 126.0, "8A", 0.88, -7.5, 0.88, 0.69),
    ("t-0002", "Nightfield (Remix)", "Kepler Grove", 0.90, 126.0, "8A", 0.86, -7.4, 0.87, 0.70),
    ("t-0003", "Drift Layer", "Kepler Grove", 0.89, 122.0, "9A", 0.77, -8.8, 0.90, 0.66),
    ("t-0004", "Slow Tide", "Mara Vale", 0.86, 62.0, "8A", 0.75, -9.0, 0.95, 0.60),
    ("t-0005", "Copper Dust", "Juno Reef", 0.88, 138.0, "3B", 0.60, -6.0, 0.40, 0.80),
    ("t-0006", "Inner Field", "A-1021", 0.94, 124.0, "8A", 0.80, -8.0, 0.92, 0.72),
)

TENANT_A = "t-77"
TENANT_B = "t-88"

# Invented songs in the shared catalog. It is large on purpose; the tenants have only a few uploads.
SHARED_FILLER = 600
SONGS_PER_ARTIST = 4

# Invented songs are never closer to the query than this. The best of them scores about 0.61, so the
# six songs of the document (0.72 and more) keep the highest scores.
FILLER_MAX_COSINE = 0.55

# fmt: off
ARTISTS_A = (
    "Halide Bloom", "Vesper Lane", "Quiet Ferrite", "Nordal Set", "Amber Kiln",
    "Soft Meridian", "Cobalt Hour", "Pale Orbit", "Tin Garden", "Low Signal",
    "Marrow Fields", "Glass Harbour", "Rust Chapel",
)
ARTISTS_B = ("Studio B Collective", "Ember Rota", "Null Coast", "Saltwire", "Dim Atlas")

# Two-word names for the 150 artists of the shared catalog.
ARTIST_FIRST = (
    "Northern", "Paper", "Velvet", "Granite", "Hollow", "Saffron", "Cedar",
    "Lunar", "Harbor", "Ashen", "Tundra", "Opal", "Cinder", "Willow", "Basalt",
)
ARTIST_SECOND = (
    "Union", "Theory", "Choir", "Division", "Society", "Parade", "Assembly",
    "Project", "Quartet", "Machine",
)

TITLE_PARTS_FIRST = (
    "Hollow", "Amber", "Quiet", "Distant", "Paper", "Iron", "Violet", "Slow",
    "Northern", "Dusty", "Second", "Winter", "Shallow", "Bright", "Soft",
    "Hidden", "Golden", "Silent", "Frozen", "Crimson", "Velvet", "Marble",
    "Copper", "Silver", "Midnight", "Morning", "Autumn", "Summer", "Narrow",
    "Open", "Pale", "Deep", "Wild", "Still", "Faded", "Broken", "Gentle",
    "Rising", "Endless", "Hazy",
)
TITLE_PARTS_SECOND = (
    "Harbour", "Signal", "Meridian", "Chapel", "Orbit", "Garden", "Tide",
    "Field", "Layer", "Dust", "Current", "Window", "Lantern", "Mirror", "Season",
    "Valley", "River", "Tower", "Bridge", "Shore", "Anchor", "Compass", "Ember",
    "Prism", "Echo", "Drift", "Shadow", "Circuit", "Horizon", "Pulse", "Canyon",
    "Terrace", "Beacon", "Thread", "Vessel", "Meadow", "Glacier", "Summit",
    "Corridor", "Spiral",
)
# fmt: on


def unit_vector(cosine_to_query: float, axis: int) -> list[float]:
    """Return a vector of length 1 whose perpendicular part lies on one axis, for exact numbers."""
    if axis <= 0 or axis >= VECTOR_DIM:
        raise ValueError(f"axis {axis} does not exist in {VECTOR_DIM} dimensions")
    values = [0.0] * VECTOR_DIM
    values[0] = cosine_to_query
    values[axis] = math.sqrt(max(0.0, 1.0 - cosine_to_query * cosine_to_query))
    return [round(value, 6) for value in values]


def random_vector(rng: random.Random, cosine_to_query: float) -> list[float]:
    """Return a vector of length 1 whose perpendicular part has a random direction.

    There are only 255 axes and hundreds of songs. Two random directions are almost perpendicular to
    each other, so no duplicates appear by chance.
    """
    rest = [rng.gauss(0.0, 1.0) for _ in range(VECTOR_DIM - 1)]
    norm = math.sqrt(sum(value * value for value in rest))
    scale = math.sqrt(max(0.0, 1.0 - cosine_to_query * cosine_to_query)) / norm
    return [round(cosine_to_query, 6)] + [round(value * scale, 6) for value in rest]


def shared_artists(count: int) -> list[str]:
    """Return the first `count` two-word artist names."""
    names = [f"{first} {second}" for second in ARTIST_SECOND for first in ARTIST_FIRST]
    if count > len(names):
        raise RuntimeError(f"{count} artists needed, only {len(names)} names available")
    return names[:count]


def unique_title(rng: random.Random, used: set[str]) -> str:
    """Return a title that is not used yet.

    Equal titles would be removed as duplicates. The only duplicate made on purpose is "Nightfield
    (Remix)".
    """
    for _ in range(500):
        title = f"{rng.choice(TITLE_PARTS_FIRST)} {rng.choice(TITLE_PARTS_SECOND)}"
        if title not in used:
            used.add(title)
            return title
    raise RuntimeError("no unused title found")


def make_entry(
    song_id: str,
    tenant_id: str,
    title: str,
    artist: str,
    cosine_to_query: float,
    axis: int,
    bpm: float,
    key: str,
    key_confidence: float,
    loudness_lufs: float,
    instrumental: float,
    dark: float,
) -> dict:
    return {
        "song_id": song_id,
        "tenant_id": tenant_id,
        "title": title,
        "artist": artist,
        "features": {
            "vector": unit_vector(cosine_to_query, axis),
            "bpm": round(bpm, 1),
            "key": key,
            "key_confidence": round(key_confidence, 2),
            "loudness_lufs": round(loudness_lufs, 1),
            "moods": {
                MOOD_INSTRUMENTAL: round(instrumental, 2),
                MOOD_DARK: round(dark, 2),
            },
        },
    }


def make_filler(
    rng: random.Random,
    song_id: str,
    tenant_id: str,
    artist: str,
    used_titles: set[str],
    in_demo_window: bool,
) -> dict:
    """Return one invented song.

    A song `in_demo_window` is instrumental and has a tempo from 118 to 130. Every artist has one,
    so a search with these filters finds ten songs by different artists.
    """
    bpm = rng.uniform(118.0, 130.0) if in_demo_window else rng.uniform(60.0, 180.0)
    instrumental = rng.uniform(0.6, 1.0) if in_demo_window else rng.uniform(0.0, 1.0)
    return {
        "song_id": song_id,
        "tenant_id": tenant_id,
        "title": unique_title(rng, used_titles),
        "artist": artist,
        "features": {
            "vector": random_vector(rng, rng.uniform(0.10, FILLER_MAX_COSINE)),
            "bpm": round(bpm, 1),
            "key": rng.choice(CAMELOT_KEYS),
            "key_confidence": round(rng.uniform(0.40, 0.95), 2),
            "loudness_lufs": round(rng.uniform(-14.0, -5.0), 1),
            "moods": {
                MOOD_INSTRUMENTAL: round(instrumental, 2),
                MOOD_DARK: round(rng.uniform(0.0, 1.0), 2),
            },
        },
    }


def build_catalog() -> dict:
    """Return the shared catalog and the uploads of two tenants.

    The example of the document is in the shared catalog, because only shared songs can be results.
    """
    rng = random.Random(SEED)
    tracks: list[dict] = []
    # Invented songs must not repeat the titles of the document.
    used_titles: set[str] = {row[1] for row in DOCUMENT_TRACKS}

    # --- Shared catalog: the query of the document. Its vector is the first axis itself. ---
    query = make_entry(
        "t-0000",
        SHARED_CATALOG,
        "Pateikta daina",
        "A-1021",
        cosine_to_query=1.0,
        axis=1,
        bpm=124.0,
        key="8A",
        key_confidence=0.81,
        loudness_lufs=-8.2,
        instrumental=0.93,
        dark=0.71,
    )
    query["features"]["vector"] = [1.0] + [0.0] * (VECTOR_DIM - 1)
    tracks.append(query)

    # --- Shared catalog: the six candidates of the document, one axis each ---
    axis = 1
    for row in DOCUMENT_TRACKS:
        (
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
        ) = row
        tracks.append(
            make_entry(
                song_id,
                SHARED_CATALOG,
                title,
                artist,
                cosine_to_query,
                axis,
                bpm,
                key,
                key_confidence,
                loudness_lufs,
                instrumental,
                dark,
            )
        )
        axis += 1

    # --- Shared catalog: invented songs ---
    song_number = 7
    for artist in shared_artists(SHARED_FILLER // SONGS_PER_ARTIST):
        for position in range(SONGS_PER_ARTIST):
            tracks.append(
                make_filler(
                    rng,
                    f"t-{song_number:04d}",
                    SHARED_CATALOG,
                    artist,
                    used_titles,
                    in_demo_window=position == 0,
                )
            )
            song_number += 1

    # --- Uploads of tenant t-77. They are never results, only songs to search by. ---
    song_number = 2000
    for artist in ARTISTS_A:
        for position in range(SONGS_PER_ARTIST):
            tracks.append(
                make_filler(
                    rng,
                    f"t-{song_number:04d}",
                    TENANT_A,
                    artist,
                    used_titles,
                    in_demo_window=position == 0,
                )
            )
            song_number += 1

    # --- Uploads of tenant t-88 ---
    song_number = 3000
    for artist in ARTISTS_B:
        for position in range(SONGS_PER_ARTIST):
            tracks.append(
                make_filler(
                    rng,
                    f"t-{song_number:04d}",
                    TENANT_B,
                    artist,
                    used_titles,
                    in_demo_window=position == 0,
                )
            )
            song_number += 1

    return {
        "feature_set": FEATURE_SET,
        "generated_with_seed": SEED,
        "tracks": tracks,
    }


def main() -> int:
    catalog = build_catalog()
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with OUTPUT_PATH.open("w", encoding="utf-8", newline="\n") as handle:
        json.dump(catalog, handle, ensure_ascii=False, indent=1)
        handle.write("\n")

    by_tenant: dict[str, int] = {}
    for track in catalog["tracks"]:
        by_tenant[track["tenant_id"]] = by_tenant.get(track["tenant_id"], 0) + 1
    size_kb = OUTPUT_PATH.stat().st_size / 1024

    print(f"Written: {OUTPUT_PATH}")
    print(f"Songs: {len(catalog['tracks'])} ({size_kb:.0f} KB), seed {SEED}")
    for tenant, count in sorted(by_tenant.items()):
        print(f"  tenant {tenant}: {count}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

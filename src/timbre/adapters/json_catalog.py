"""A catalog in a JSON file. This module only reads and writes the file.

The file is read once. After that `InMemoryCatalog` answers all questions.
"""

import json
import os
from pathlib import Path
from typing import Any

from ..domain import messages
from ..domain.models import CandidatePool, Features, FilterSpec, Track
from .in_memory import InMemoryCatalog

# Three folders up from src/timbre/adapters/.
PROJECT_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_CATALOG_PATH = PROJECT_ROOT / "data" / "catalog.json"


class JsonCatalogRepository:
    """A `CatalogRepository` over a file. `skipped` has the songs that could not be used."""

    def __init__(self, path: str | os.PathLike[str] | None = None) -> None:
        self.path = Path(path) if path is not None else DEFAULT_CATALOG_PATH
        if not self.path.is_file():
            raise FileNotFoundError(messages.catalog_not_found(self.path))

        with self.path.open("r", encoding="utf-8") as handle:
            raw = json.load(handle)

        self.feature_set: str = raw.get("feature_set", "synthetic-v1")
        self.generated_with_seed = raw.get("generated_with_seed")

        tracks: list[Track] = []
        skipped: list[tuple[str, str]] = []
        for entry in raw.get("tracks", []):
            song_id = str(entry.get("song_id", "?"))
            try:
                tracks.append(self._build_track(entry))
            except (ValueError, TypeError, KeyError) as error:
                # One bad song must not take all the others down with it.
                skipped.append((song_id, str(error)))

        self.skipped: list[tuple[str, str]] = skipped
        self._catalog = InMemoryCatalog(tracks)

    def _build_track(self, entry: dict[str, Any]) -> Track:
        features_raw = entry["features"]
        features = Features(
            vector=tuple(float(x) for x in features_raw["vector"]),
            bpm=float(features_raw["bpm"]),
            key=str(features_raw.get("key", "")),
            key_confidence=float(features_raw.get("key_confidence", 0.0)),
            loudness_lufs=float(features_raw["loudness_lufs"]),
            moods={str(k): float(v) for k, v in features_raw.get("moods", {}).items()},
            feature_set=self.feature_set,
        )
        return Track(
            song_id=str(entry["song_id"]),
            tenant_id=str(entry["tenant_id"]),
            title=str(entry["title"]),
            artist=str(entry["artist"]),
            features=features,
        )

    def get_track(self, tenant_id: str, song_id: str) -> Track | None:
        return self._catalog.get_track(tenant_id, song_id)

    def find_by_title_artist(
        self, tenant_id: str, title: str, artist: str | None = None
    ) -> list[Track]:
        return self._catalog.find_by_title_artist(tenant_id, title, artist)

    def fetch_candidates(
        self,
        tenant_id: str,
        query: Track,
        filters: FilterSpec,
        pool_size: int,
    ) -> CandidatePool:
        return self._catalog.fetch_candidates(tenant_id, query, filters, pool_size)

    def remove_track(self, tenant_id: str, song_id: str) -> bool:
        """Remove the song and, if there was one, write the file again."""
        removed = self._catalog.remove_track(tenant_id, song_id)
        if removed:
            self._save()
        return removed

    def _save(self) -> None:
        """Write a temporary file, then swap it in: a crash cannot leave half a catalog."""
        payload = {
            "feature_set": self.feature_set,
            "generated_with_seed": self.generated_with_seed,
            "tracks": [
                {
                    "song_id": track.song_id,
                    "tenant_id": track.tenant_id,
                    "title": track.title,
                    "artist": track.artist,
                    "features": {
                        "vector": list(track.features.vector),
                        "bpm": track.features.bpm,
                        "key": track.features.key,
                        "key_confidence": track.features.key_confidence,
                        "loudness_lufs": track.features.loudness_lufs,
                        "moods": dict(track.features.moods),
                    },
                }
                for track in self._catalog.all_tracks()
            ],
        }
        temporary = self.path.with_suffix(".json.tmp")
        with temporary.open("w", encoding="utf-8") as handle:
            json.dump(payload, handle, ensure_ascii=False, indent=2)
        temporary.replace(self.path)

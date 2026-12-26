"""A catalog in a JSON file. This module only reads and writes the file.

The file is read once, and `InMemoryCatalog` answers all questions. It is read again only before a
song is removed.
"""

import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ..domain import messages
from ..domain.models import CandidatePool, Features, FilterSpec, Track
from .in_memory import InMemoryCatalog, is_readable

# Three folders up from src/timbre/adapters/.
PROJECT_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_CATALOG_PATH = PROJECT_ROOT / "data" / "catalog.json"


@dataclass(frozen=True)
class SkippedSong:
    """A song of the file that could not be used, and why."""

    tenant_id: str | None  # None if the file does not say whose song it is
    song_id: str
    reason: str


class JsonCatalogRepository:
    """A `CatalogRepository` over a file."""

    def __init__(self, path: str | os.PathLike[str] | None = None) -> None:
        self.path = Path(path) if path is not None else DEFAULT_CATALOG_PATH
        if not self.path.is_file():
            raise FileNotFoundError(messages.catalog_not_found(self.path))

        raw = self._read()
        self.feature_set: str = raw.get("feature_set", "synthetic-v1")

        tracks: list[Track] = []
        skipped: list[SkippedSong] = []
        for entry in raw.get("tracks", []):
            try:
                tracks.append(self._build_track(entry))
            except (ValueError, TypeError, KeyError) as error:
                # One bad song must not take all the others down with it.
                owner = entry.get("tenant_id")
                skipped.append(
                    SkippedSong(
                        tenant_id=owner if isinstance(owner, str) else None,
                        song_id=str(entry.get("song_id", "?")),
                        reason=str(error),
                    )
                )

        self._skipped = skipped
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

    def skipped_for(self, tenant_id: str) -> list[SkippedSong]:
        """Return the skipped songs that this tenant may know about."""
        return [song for song in self._skipped if is_readable(song.tenant_id, tenant_id)]

    @property
    def skipped_without_owner(self) -> int:
        """Only a number, because an id could belong to another tenant."""
        return sum(song.tenant_id is None for song in self._skipped)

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
        """Take the song out of the file and leave everything else in it as it was."""
        if not self._catalog.remove_track(tenant_id, song_id):
            return False
        # Read the file again: another program may have changed it since it was loaded.
        raw = self._read()
        raw["tracks"] = [
            entry
            for entry in raw["tracks"]
            if (entry.get("tenant_id"), entry.get("song_id")) != (tenant_id, song_id)
        ]
        self._write(raw)
        return True

    def _read(self) -> dict[str, Any]:
        with self.path.open("r", encoding="utf-8") as handle:
            raw: dict[str, Any] = json.load(handle)
        return raw

    def _write(self, raw: dict[str, Any]) -> None:
        """Write a temporary file, then swap it in: a crash cannot leave half a catalog.

        The layout is the one `scripts/seed_catalog.py` uses. Otherwise every line of the file would
        change.
        """
        temporary = self.path.with_suffix(".json.tmp")
        try:
            with temporary.open("w", encoding="utf-8", newline="\n") as handle:
                json.dump(raw, handle, ensure_ascii=False, indent=1)
                handle.write("\n")
            temporary.replace(self.path)
        finally:
            temporary.unlink(missing_ok=True)

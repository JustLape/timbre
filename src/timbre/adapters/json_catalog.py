"""A catalog in a JSON file. This module only reads and writes the file.

The file is read once, and `InMemoryCatalog` answers all questions. It is read again only before a
song is removed.
"""

import json
import math
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ..domain import messages
from ..domain.errors import ErrorCode, TimbreError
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


def _field(data: Any, name: str, *kinds: type, default: Any = None) -> Any:
    """Return a field of a song, or `default` if the file gives no value.

    A value of another kind, or none at all without a default, is a `ValueError` with a reason.
    """
    value = data.get(name) if isinstance(data, dict) else None
    if value is None:
        value = default
    if value is None:
        raise ValueError(messages.missing_field(name))
    if isinstance(value, bool) or not isinstance(value, kinds):
        raise ValueError(messages.wrong_field(name, value))
    return value


def _numbers(data: Any, name: str) -> dict[str, float]:
    """Return a field that holds numbers by name, for example the moods. The song may have none."""
    numbers = _field(data, name, dict, default={})
    return {key: float(_field(numbers, key, int, float)) for key in numbers}


def _text_or_none(data: Any, name: str) -> str | None:
    """Return a text field of an entry that may be damaged. None if there is nothing usable."""
    value = data.get(name) if isinstance(data, dict) else None
    return value if isinstance(value, str) and value.strip() else None


class JsonCatalogRepository:
    """A `CatalogRepository` over a file."""

    def __init__(self, path: str | os.PathLike[str] | None = None) -> None:
        self.path = Path(path) if path is not None else DEFAULT_CATALOG_PATH
        if not self.path.is_file():
            raise TimbreError(ErrorCode.CATALOG_ERROR, messages.catalog_not_found(self.path))

        raw = self._read()
        self.feature_set: str = raw.get("feature_set", "synthetic-v1")

        tracks: dict[tuple[str, str], Track] = {}
        skipped: list[SkippedSong] = []
        for entry in raw["tracks"]:
            try:
                track = self._build_track(entry)
                if track.identity in tracks:
                    raise ValueError(messages.REPEATED_ID)
                tracks[track.identity] = track
            except (ValueError, OverflowError) as error:
                # One bad song must not take all the others down with it.
                skipped.append(
                    SkippedSong(
                        tenant_id=_text_or_none(entry, "tenant_id"),
                        song_id=_text_or_none(entry, "song_id") or "?",
                        reason=str(error),
                    )
                )

        self._skipped = skipped
        self._catalog = InMemoryCatalog(list(tracks.values()))

    def _build_track(self, entry: Any) -> Track:
        data = _field(entry, "features", dict)
        features = Features(
            # What is not a number becomes NaN. `Features` refuses it and says where it is. For
            # `isinstance`, true and false would be numbers too.
            vector=tuple(
                float(value) if type(value) in (int, float) else math.nan
                for value in _field(data, "vector", list)
            ),
            bpm=float(_field(data, "bpm", int, float)),
            key=_field(data, "key", str, default=""),
            key_confidence=float(_field(data, "key_confidence", int, float, default=0.0)),
            loudness_lufs=float(_field(data, "loudness_lufs", int, float)),
            moods=_numbers(data, "moods"),
            feature_set=_field(data, "feature_set", str, default=self.feature_set),
            extra=_numbers(data, "extra"),
        )
        return Track(
            song_id=_field(entry, "song_id", str),
            tenant_id=_field(entry, "tenant_id", str),
            title=_field(entry, "title", str),
            artist=_field(entry, "artist", str),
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
        """Take the song out of the file and leave everything else in it as it was.

        All entries with this owner and id go. If a repeated one stayed, the song would come back.
        """
        if not self._catalog.remove_track(tenant_id, song_id):
            return False
        # Read the file again: another program may have changed it since it was loaded.
        raw = self._read()
        raw["tracks"] = [
            entry
            for entry in raw["tracks"]
            if (_text_or_none(entry, "tenant_id"), _text_or_none(entry, "song_id"))
            != (tenant_id, song_id)
        ]
        self._write(raw)
        return True

    def _read(self) -> dict[str, Any]:
        try:
            # "utf-8-sig" also accepts the invisible mark that some Windows editors put first.
            raw = json.loads(self.path.read_text(encoding="utf-8-sig"))
        except ValueError as error:  # broken JSON or another encoding
            raise self._damaged(messages.wrong_file_format(error)) from error
        if not isinstance(raw, dict) or not isinstance(raw.get("tracks"), list):
            raise self._damaged(messages.NO_TRACKS)
        return raw

    def _damaged(self, reason: str) -> TimbreError:
        return TimbreError(ErrorCode.CATALOG_ERROR, messages.catalog_damaged(self.path, reason))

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

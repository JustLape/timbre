"""A catalog in memory: who sees what, the filters and the closest songs.

`JsonCatalogRepository` keeps its songs here too, so tests check the same rules that the program
uses.
"""

from collections.abc import Sequence

from ..domain.constants import (
    INSTRUMENTAL_THRESHOLD,
    MOOD_INSTRUMENTAL,
    SHARED_CATALOG,
)
from ..domain.models import CandidatePool, FilterSpec, Track
from ..domain.scoring import cosine, parse_camelot
from ..domain.selection import fold, same_artist


def is_readable(owner: str | None, tenant_id: str) -> bool:
    """Tell whether a tenant may know about a song of this owner: a shared one or their own."""
    return owner in (SHARED_CATALOG, tenant_id)


def passes_bpm(track: Track, filters: FilterSpec) -> bool:
    """A limit that is not given lets every song through."""
    bpm = track.features.bpm
    not_too_slow = filters.bpm_min is None or bpm >= filters.bpm_min
    not_too_fast = filters.bpm_max is None or bpm <= filters.bpm_max
    return not_too_slow and not_too_fast


def passes_instrumental(track: Track, filters: FilterSpec) -> bool:
    """The mood tells whether a song is instrumental. A second field could contradict it."""
    if not filters.instrumental_only:
        return True
    return track.features.moods.get(MOOD_INSTRUMENTAL, 0.0) >= INSTRUMENTAL_THRESHOLD


def passes_key(track: Track, filters: FilterSpec) -> bool:
    """Only the same key passes, not the ones that go well with it: the key score does that."""
    if filters.key is None:
        return True
    return parse_camelot(track.features.key) == parse_camelot(filters.key)


# Every filter, under the name that the results use to say which one to loosen.
FILTERS = {"bpm": passes_bpm, "instrumental": passes_instrumental, "key": passes_key}


def passes_all(track: Track, filters: FilterSpec) -> bool:
    return all(passes(track, filters) for passes in FILTERS.values())


class InMemoryCatalog:
    """A `CatalogRepository` over a list of songs.

    All methods start from `_readable`, `_searchable` or `_owned`, so none of them can forget to
    check the tenant. Only this code protects the songs: there is no database to stop a mistake.
    """

    def __init__(self, tracks: Sequence[Track]) -> None:
        self._tracks: list[Track] = list(tracks)

    def _readable(self, tenant_id: str) -> list[Track]:
        """Songs to search by: the shared ones and the tenant's own.

        If two have the same id, the own one hides the shared one, so an id always means one song.
        """
        own = {track.song_id for track in self._tracks if track.tenant_id == tenant_id}
        return [
            track
            for track in self._tracks
            if is_readable(track.tenant_id, tenant_id)
            and (track.tenant_id == tenant_id or track.song_id not in own)
        ]

    def _searchable(self) -> list[Track]:
        """Songs that can be results: only the shared ones.

        An uploaded song is never a result, not even for its owner. So it cannot leak to anyone.
        """
        return [track for track in self._tracks if track.tenant_id == SHARED_CATALOG]

    def _owned(self, tenant_id: str) -> list[Track]:
        """Songs that can be removed: only the tenant's own.

        The shared catalog is read-only. Visitors use its id as their own and still own nothing.
        """
        if tenant_id == SHARED_CATALOG:
            return []
        return [track for track in self._tracks if track.tenant_id == tenant_id]

    def get_track(self, tenant_id: str, song_id: str) -> Track | None:
        found = (track for track in self._readable(tenant_id) if track.song_id == song_id)
        return next(found, None)

    def find_by_title_artist(
        self, tenant_id: str, title: str, artist: str | None = None
    ) -> list[Track]:
        """Letter case and extra spaces do not matter. The songs come sorted by id."""
        found = [
            track
            for track in self._readable(tenant_id)
            if fold(track.title) == fold(title)
            and (artist is None or fold(track.artist) == fold(artist))
        ]
        found.sort(key=lambda track: track.song_id)
        return found

    def fetch_candidates(
        self,
        tenant_id: str,
        query: Track,
        filters: FilterSpec,
        pool_size: int,
    ) -> CandidatePool:
        """The answer is the same for every tenant, because only shared songs can be results."""
        visible: list[Track] = []
        by_query_artist = 0
        for track in self._searchable():
            if track.identity == query.identity:
                continue
            # The numbers of another model mean different things.
            if track.features.feature_set != query.features.feature_set:
                continue
            # The query's artist never gets into the results, so their songs must not take places.
            if same_artist(track.artist, query.artist):
                by_query_artist += passes_all(track, filters)
                continue
            visible.append(track)

        # Every filter is counted alone. If they were counted one after another, the last one would
        # always look like the strictest.
        survivors_per_filter = {
            name: sum(passes(track, filters) for track in visible)
            for name, passes in FILTERS.items()
        }

        # Filter first, then take the closest songs. The other way round, a narrow filter would
        # leave almost none of them.
        matching = [track for track in visible if passes_all(track, filters)]
        matching.sort(
            key=lambda track: (
                -cosine(query.features.vector, track.features.vector),
                track.song_id,
            )
        )

        return CandidatePool(
            candidates=matching[:pool_size],
            visible_count=len(visible),
            survivors_per_filter=survivors_per_filter,
            by_query_artist=by_query_artist,
        )

    def remove_track(self, tenant_id: str, song_id: str) -> bool:
        """A shared song stays: everyone sees it, but nobody owns it."""
        for track in self._owned(tenant_id):
            if track.song_id == song_id:
                self._tracks.remove(track)
                return True
        return False

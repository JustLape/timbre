"""What a song catalog must be able to do.

A search knows only these methods, not where the songs are kept. `Protocol` means that a catalog
does not have to inherit anything: having the methods is enough.

`tenant_id` comes first everywhere and has no default. If it is forgotten, the call fails instead of
showing someone else's songs. What a tenant sees depends on the question:

    readable    songs to search by:        the shared ones and the tenant's own
    searchable  songs that can be results: only the shared ones
    owned       songs that can be removed: only the tenant's own
"""

from typing import Protocol

from ..domain.models import CandidatePool, FilterSpec, Track


class CatalogRepository(Protocol):
    def get_track(self, tenant_id: str, song_id: str) -> Track | None:
        """Return a readable song, or None.

        If a shared song and the tenant's own have the same id, only the own one is readable.
        """

    def find_by_title_artist(
        self, tenant_id: str, title: str, artist: str | None = None
    ) -> list[Track]:
        """Return all readable songs with this title, sorted by id. The caller chooses.

        Letter case and extra spaces do not matter, neither in the title nor in the artist.
        """

    def fetch_candidates(
        self, tenant_id: str, query: Track, filters: FilterSpec, pool_size: int
    ) -> CandidatePool:
        """Return up to `pool_size` searchable songs that are closest to the query's vector.

        They go from the closest one, and the id decides between equal ones.

        These are left out first, so that they do not take places: the query itself, songs of
        another model, songs that do not pass the filters and songs by the query's artist.
        `survivors_per_filter` counts the songs that pass one filter when the others are ignored.
        """

    def remove_track(self, tenant_id: str, song_id: str) -> bool:
        """Remove an owned song. Return False if there is no such song.

        The answer is the same for another tenant's song: it must not reveal that the id exists.
        """

"""The whole search, from a request to results: which module is called and when.

Where the songs come from is not known here. The catalog is given to the constructor (dependency
injection): tests give one in memory, the program gives one in a file.
"""

import math
from collections.abc import Mapping

from ..domain import messages
from ..domain.constants import (
    DEFAULT_ARTIST_LIMIT,
    DEFAULT_LIMIT,
    POOL_SIZE,
)
from ..domain.errors import ErrorCode, TimbreError
from ..domain.explain import explain
from ..domain.models import (
    CandidatePool,
    FilterSpec,
    ResultItem,
    SearchResult,
    Track,
)
from ..domain.scoring import (
    DEFAULT_STRATEGIES,
    DEFAULT_WEIGHTS,
    cosine,
    parse_camelot,
    score_all,
    validate_weights,
)
from ..domain.selection import (
    apply_artist_limit,
    pairwise_key,
    remove_duplicates,
    select_diverse,
)
from ..ports.repository import CatalogRepository


class SearchService:
    def __init__(self, repo: CatalogRepository) -> None:
        self._repo = repo

    def search(
        self,
        *,
        tenant_id: str,
        song_id: str,
        filters: FilterSpec,
        weights: Mapping[str, float] = DEFAULT_WEIGHTS,
        limit: int = DEFAULT_LIMIT,
        artist_limit: int = DEFAULT_ARTIST_LIMIT,
    ) -> SearchResult:
        """Find songs similar to one song of the catalog.

        The request is checked first: if it is wrong, there is no point in searching.
        """
        # 1. Check the weights.
        validate_weights(weights, DEFAULT_STRATEGIES)

        # 2. Check the filters and limits.
        self._validate_filters(filters, limit, artist_limit)

        # 3. Find the query song.
        query = self._repo.get_track(tenant_id, song_id)
        if query is None:
            raise TimbreError(
                ErrorCode.TRACK_NOT_FOUND,
                messages.track_not_found(song_id, tenant_id),
            )

        return self.search_similar(
            tenant_id=tenant_id,
            query=query,
            filters=filters,
            weights=weights,
            limit=limit,
            artist_limit=artist_limit,
        )

    def search_similar(
        self,
        *,
        tenant_id: str,
        query: Track,
        filters: FilterSpec,
        weights: Mapping[str, float] = DEFAULT_WEIGHTS,
        limit: int = DEFAULT_LIMIT,
        artist_limit: int = DEFAULT_ARTIST_LIMIT,
    ) -> SearchResult:
        """Find songs similar to the given one. It does not have to be in the catalog.

        The request is checked here too, because this method can be called without `search`.
        """
        validate_weights(weights, DEFAULT_STRATEGIES)
        self._validate_filters(filters, limit, artist_limit)

        # 4. From the songs that pass the filters, take the ones that sound closest. The weights do
        # not matter yet.
        pool = self._repo.fetch_candidates(tenant_id, query, filters, POOL_SIZE)
        self._check_feature_sets(query, pool.candidates)

        # 5. Compare the candidates with each other.
        pairwise = self._compute_pairwise(pool.candidates)

        # 6. Score and sort. The id decides between equal scores, so the order never varies.
        scored = score_all(query, pool.candidates, weights, DEFAULT_STRATEGIES)
        scored.sort(key=lambda item: (-item.total_score, item.track.song_id))

        # 7. Choose: duplicates, artist limit, diversity.
        after_duplicates, removed_duplicates = remove_duplicates(scored, pairwise)
        after_artist, removed_artist = apply_artist_limit(
            after_duplicates, query.artist, artist_limit
        )
        selected = select_diverse(after_artist, pairwise, limit)

        # 8. Explain.
        items = [
            ResultItem(
                track=item.track,
                total_score=item.total_score,
                criterion_scores=item.criterion_scores,
                explanations=explain(query, item),
            )
            for item in selected
        ]

        # 9. Return the results. If there are too few, say which filter to loosen.
        is_partial = len(items) < limit
        return SearchResult(
            items=items,
            is_partial=is_partial,
            most_restricting_filter=self._most_restricting_filter(pool) if is_partial else None,
            removal_counts={
                "duplicates": removed_duplicates,
                # Songs by the query's artist were left out already in step 4.
                "artist_limit": removed_artist + pool.by_query_artist,
                "diversity": len(after_artist) - len(selected),
            },
        )

    def remove(self, *, tenant_id: str, song_id: str) -> None:
        """Remove a song of the tenant. Another tenant's song is "not found", like a missing one."""
        if self._repo.remove_track(tenant_id, song_id):
            return
        # A song that can be read but not removed is a shared one.
        is_shared = self._repo.get_track(tenant_id, song_id) is not None
        raise TimbreError(
            ErrorCode.TRACK_NOT_FOUND,
            messages.shared_track_stays(song_id)
            if is_shared
            else messages.track_not_found(song_id, tenant_id),
        )

    def find_songs(self, *, tenant_id: str, title: str, artist: str | None = None) -> list[Track]:
        """Find a song by its title, for someone who does not know its id.

        All matches are returned and the user chooses. If the first one were taken, the search could
        run for a different song and nobody would notice.
        """
        found = self._repo.find_by_title_artist(tenant_id, title, artist)
        if not found:
            raise TimbreError(
                ErrorCode.TRACK_NOT_FOUND,
                messages.title_not_found(title, artist, tenant_id),
            )
        return found

    @staticmethod
    def _validate_filters(filters: FilterSpec, limit: int, artist_limit: int) -> None:
        if limit <= 0:
            raise TimbreError(
                ErrorCode.INVALID_FILTER,
                messages.limit_too_small(limit),
            )
        # A limit of 0 would remove every candidate and give an empty list without a reason.
        if artist_limit <= 0:
            raise TimbreError(
                ErrorCode.INVALID_FILTER,
                messages.artist_limit_too_small(artist_limit),
            )
        for tempo in (filters.bpm_min, filters.bpm_max):
            if tempo is not None and not math.isfinite(tempo):
                raise TimbreError(
                    ErrorCode.INVALID_FILTER,
                    messages.tempo_limit_not_a_number(tempo),
                )
        if (
            filters.bpm_min is not None
            and filters.bpm_max is not None
            and filters.bpm_min > filters.bpm_max
        ):
            raise TimbreError(
                ErrorCode.INVALID_FILTER,
                messages.empty_tempo_range(filters.bpm_min, filters.bpm_max),
            )
        if filters.key is not None and parse_camelot(filters.key) is None:
            raise TimbreError(
                ErrorCode.INVALID_FILTER,
                messages.unknown_key(filters.key),
            )

    @staticmethod
    def _check_feature_sets(query: Track, candidates: list[Track]) -> None:
        """Refuse to compare vectors of different models: their numbers mean different things.

        The user cannot fix this, so it is a `ValueError` and not a `TimbreError`.
        """
        expected = query.features.feature_set
        for candidate in candidates:
            if candidate.features.feature_set != expected:
                raise ValueError(
                    f"feature sets differ: the query has {expected!r}, "
                    f"{candidate.song_id!r} has {candidate.features.feature_set!r}"
                )

    @staticmethod
    def _compute_pairwise(candidates: list[Track]) -> dict[tuple[str, str], float]:
        """Compare every pair of candidates, for duplicates and diversity."""
        pairwise: dict[tuple[str, str], float] = {}
        for index, first in enumerate(candidates):
            for second in candidates[index + 1 :]:
                key = pairwise_key(first.song_id, second.song_id)
                pairwise[key] = cosine(first.features.vector, second.features.vector)
        return pairwise

    @staticmethod
    def _most_restricting_filter(pool: CandidatePool) -> str | None:
        """Name the filter that lets the fewest songs through, or None if no filter is to blame.

        If all places for candidates are taken, enough songs passed the filters. Something else made
        the list short: duplicates, the artist limit or POOL_SIZE itself.
        """
        if len(pool.candidates) >= POOL_SIZE:
            return None
        removing = {
            name: count
            for name, count in pool.survivors_per_filter.items()
            if count < pool.visible_count
        }
        return min(removing, key=lambda name: (removing[name], name), default=None)

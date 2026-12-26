"""Choose the final list from scored songs that are sorted from the best.

Three rules, always in this order: duplicates, artist limit, diversity. If diversity went first, it
would spend its places on songs that the artist limit removes.

The rules need to know how similar the candidates are to each other. These numbers are given as
`pairwise`; they are not calculated here.
"""

import re
from collections.abc import Mapping, Sequence

from .constants import (
    DEFAULT_ARTIST_LIMIT,
    DUPLICATE_COSINE,
    MMR_PENALTY,
    MMR_RELEVANCE,
)
from .models import ScoredTrack

# Exactly the list in the stage I document. A word like "edit" would damage real titles, for example
# "The Edit".
_VERSION_MARKERS = ("radio edit", "remastered", "remaster", "remix", "live")

_BRACKETS = re.compile(r"[\(\[][^\)\]]*[\)\]]")
_FEATURING = re.compile(r"\b(feat|ft|featuring)\b.*$")
_NON_WORD = re.compile(r"[^\w\s]")
_SPACES = re.compile(r"\s+")


def pairwise_key(a: str, b: str) -> tuple[str, str]:
    """Put two ids in a fixed order, so that (A, B) and (B, A) are the same pair."""
    return (a, b) if a <= b else (b, a)


def normalize_title(title: str) -> str:
    """Leave only the part of a title that all versions of the song share.

    The guest is cut together with the name. Otherwise "Nightfield feat. Mara Vale" would become
    "nightfield mara vale" and would not match "Nightfield".
    """
    text = title.casefold()
    text = _BRACKETS.sub(" ", text)
    text = _FEATURING.sub(" ", text)
    for marker in _VERSION_MARKERS:
        text = re.sub(rf"\b{marker}\b", " ", text)
    text = _NON_WORD.sub(" ", text)
    return _SPACES.sub(" ", text).strip()


def remove_duplicates(
    scored: Sequence[ScoredTrack],
    pairwise: Mapping[tuple[str, str], float],
) -> tuple[list[ScoredTrack], int]:
    """Keep the best of the songs that are the same, and count the removed ones.

    Two songs are the same if their normalized titles match or their cosine is above
    DUPLICATE_COSINE. A pair that is not in `pairwise` is not a duplicate.
    """
    kept: list[ScoredTrack] = []
    kept_titles: set[str] = set()
    removed = 0

    for candidate in scored:
        title = normalize_title(candidate.track.title)
        # "Live", "Remix" and "!!!" all become "". That does not make them the same song.
        is_duplicate = bool(title) and title in kept_titles
        if not is_duplicate:
            for already in kept:
                key = pairwise_key(candidate.track.song_id, already.track.song_id)
                similarity = pairwise.get(key)
                if similarity is not None and similarity > DUPLICATE_COSINE:
                    is_duplicate = True
                    break
        if is_duplicate:
            removed += 1
        else:
            kept.append(candidate)
            if title:
                kept_titles.add(title)

    return kept, removed


def apply_artist_limit(
    scored: Sequence[ScoredTrack],
    query_artist: str,
    per_artist: int = DEFAULT_ARTIST_LIMIT,
) -> tuple[list[ScoredTrack], int]:
    """Keep the best `per_artist` songs of each artist and none by the query's artist.

    `scored` must be sorted by score: the first songs of an artist are the ones that stay.
    """
    query_key = query_artist.casefold().strip()
    seen: dict[str, int] = {}
    kept: list[ScoredTrack] = []
    removed = 0

    for candidate in scored:
        artist = candidate.track.artist.casefold().strip()
        if artist == query_key or seen.get(artist, 0) >= per_artist:
            removed += 1
            continue
        seen[artist] = seen.get(artist, 0) + 1
        kept.append(candidate)

    return kept, removed


def select_diverse(
    scored: Sequence[ScoredTrack],
    pairwise: Mapping[tuple[str, str], float],
    limit: int,
) -> list[ScoredTrack]:
    """Pick up to `limit` songs one by one, so that they are not all alike (MMR).

    Every step takes the song with the highest score after a penalty for being similar to the songs
    already chosen. The first one has no penalty, so it is always the song with the best score.
    """
    remaining = list(scored)
    selected: list[ScoredTrack] = []

    while remaining and len(selected) < limit:
        # The id decides between equal values, so every run gives the same list.
        best = min(
            remaining,
            key=lambda c: (-_adjusted_score(c, selected, pairwise), c.track.song_id),
        )
        selected.append(best)
        remaining.remove(best)

    return selected


def _adjusted_score(
    candidate: ScoredTrack,
    selected: Sequence[ScoredTrack],
    pairwise: Mapping[tuple[str, str], float],
) -> float:
    """Lower the score by the similarity to the closest of the chosen songs."""
    similarities = [
        pairwise[key]
        for already in selected
        if (key := pairwise_key(candidate.track.song_id, already.track.song_id)) in pairwise
    ]
    penalty = max(similarities, default=0.0)
    return MMR_RELEVANCE * candidate.total_score - MMR_PENALTY * penalty

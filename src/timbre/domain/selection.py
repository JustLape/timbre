"""Choose the final list from scored songs that are sorted from the best.

Three rules, always in this order: duplicates, artist limit, diversity. The order is approved in the
stage I document. If diversity went first, it would spend its places on songs that the artist limit
removes.

The rules need to know how similar the candidates are to each other. These numbers are given as
`pairwise`; they are not calculated here.
"""

import re
import unicodedata
from collections.abc import Mapping, Sequence

from .constants import (
    DEFAULT_ARTIST_LIMIT,
    DUPLICATE_COSINE,
    MMR_PENALTY,
    MMR_RELEVANCE,
)
from .models import ScoredTrack

# Exactly the list in the stage I document. It must not grow: every word also damages some real
# title, as "live" does "Live Forever". So duplicates must have the same artist too.
_VERSION_MARKERS = ("radio edit", "remastered", "remaster", "remix", "live")

_BRACKETS = re.compile(r"[\(\[][^\)\]]*[\)\]]")
# A guest: "song feat. mara", "adele (ft mara)".
_GUEST = re.compile(
    r"""
    [\s(\[]                                      # something goes before: not "Ft. Worth Blues"
    (?: feat | featuring | (?<!\d\s) ft ) \b     # after a number it means feet: "6 ft Under"
    \W* (?! (?: feat | featuring | ft ) \b ) \w  # a name goes after: not "Little Feat"
    .*
    """,
    re.VERBOSE,
)
_NON_WORD = re.compile(r"[^\w\s]")
_SPACES = re.compile(r"\s+")


def fold(text: str) -> str:
    """Make equal what a person would call the same: letter case, spaces and Unicode form."""
    return " ".join(unicodedata.normalize("NFC", text).casefold().split())


def main_artist(artist: str) -> str:
    """Leave out the guests: "Adele feat. Mara" and "Adele" are the same artist.

    After a number "ft" means feet here too, so "Maroon 5 ft. Mara" stays another artist.
    """
    return _GUEST.sub("", fold(artist)).strip()


def same_artist(first: str, second: str) -> bool:
    """Compare two artists. An unknown one is not the same as anybody."""
    artist = main_artist(first)
    return bool(artist) and artist == main_artist(second)


def pairwise_key(a: str, b: str) -> tuple[str, str]:
    """Put two ids in a fixed order, so that (A, B) and (B, A) are the same pair.

    The ids are enough while all candidates have one owner, the shared catalog.
    """
    return (a, b) if a <= b else (b, a)


def normalize_title(title: str) -> str:
    """Leave only the part of a title that all versions of the song share.

    The guest is cut together with the name. Otherwise "Nightfield feat. Mara Vale" would become
    "nightfield mara vale" and would not match "Nightfield".

    Brackets are cut with everything in them, as the document says. So "Suite (Part 1)" and "Suite
    (Part 2)" become one title.
    """
    text = _BRACKETS.sub(" ", fold(title))
    text = _GUEST.sub(" ", text)
    for marker in _VERSION_MARKERS:
        text = re.sub(rf"\b{marker}\b", " ", text)
    text = _NON_WORD.sub(" ", text)
    return _SPACES.sub(" ", text).strip()


def remove_duplicates(
    scored: Sequence[ScoredTrack],
    pairwise: Mapping[tuple[str, str], float],
) -> tuple[list[ScoredTrack], int]:
    """Remove the copies of the query. Of songs that are the same, keep only the best one.

    Two songs are the same if both the title and the artist match, or if their cosine is above
    DUPLICATE_COSINE. If a pair is not in `pairwise`, only the title and the artist decide.

    Returns the songs that stay and the number of removed ones.
    """
    kept: list[ScoredTrack] = []
    kept_works: set[tuple[str, str]] = set()
    removed = 0

    for candidate in scored:
        work = (normalize_title(candidate.track.title), main_artist(candidate.track.artist))
        # "Live" and "!!!" leave an empty title, and the artist may be unknown. Two unknown things
        # are not the same thing.
        same_work = all(work) and work in kept_works
        # The vector score is the cosine with the query.
        copy_of_query = candidate.criterion_scores.get("vector", 0.0) > DUPLICATE_COSINE
        same_recording = any(
            pairwise.get(pairwise_key(candidate.track.song_id, already.track.song_id), 0.0)
            > DUPLICATE_COSINE
            for already in kept
        )
        if same_work or copy_of_query or same_recording:
            removed += 1
        else:
            kept.append(candidate)
            kept_works.add(work)

    return kept, removed


def apply_artist_limit(
    scored: Sequence[ScoredTrack],
    query_artist: str,
    per_artist: int = DEFAULT_ARTIST_LIMIT,
) -> tuple[list[ScoredTrack], int]:
    """Keep the best `per_artist` songs of each artist and none by the query's artist.

    `scored` must be sorted by score: the first songs of an artist are the ones that stay.
    """
    query_key = main_artist(query_artist)
    seen: dict[str, int] = {}
    kept: list[ScoredTrack] = []
    removed = 0

    for candidate in scored:
        artist = main_artist(candidate.track.artist)
        # Songs without an artist may be by different people, so they are not limited.
        if artist and (artist == query_key or seen.get(artist, 0) >= per_artist):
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
    """The score after a penalty for being similar to the closest of the chosen songs.

    The similarity is a cosine. If it is negative, the penalty turns into a small bonus.
    """
    similarities = [
        pairwise[key]
        for already in selected
        if (key := pairwise_key(candidate.track.song_id, already.track.song_id)) in pairwise
    ]
    penalty = max(similarities, default=0.0)
    return MMR_RELEVANCE * candidate.total_score - MMR_PENALTY * penalty

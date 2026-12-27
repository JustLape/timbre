"""Why a song is in the results, in words. What the two songs share most comes first.

The weights do not matter here: a reason says what is alike, not what decided the order.

Every result has at least MIN_EXPLANATIONS reasons. If too few of its features are close, general
reasons with scores fill the gap.
"""

from collections.abc import Mapping

from . import messages
from .constants import INSTRUMENTAL_THRESHOLD, MIN_EXPLANATIONS, MOOD_INSTRUMENTAL
from .models import Features, ScoredTrack, Track


def _is_tempo_doubled(query: Features, candidate: Features) -> bool:
    """Tell whether the tempos are closest when one of them is doubled."""
    direct = abs(query.bpm - candidate.bpm)
    doubled = min(
        abs(2 * query.bpm - candidate.bpm),
        abs(query.bpm - 2 * candidate.bpm),
    )
    return doubled < direct


def _both_instrumental(query: Features, candidate: Features) -> bool:
    return (
        query.moods.get(MOOD_INSTRUMENTAL, 0.0) >= INSTRUMENTAL_THRESHOLD
        and candidate.moods.get(MOOD_INSTRUMENTAL, 0.0) >= INSTRUMENTAL_THRESHOLD
    )


def explain(
    query: Track,
    candidate: ScoredTrack,
    min_count: int = MIN_EXPLANATIONS,
) -> list[str]:
    """Return the reasons for one result: one for every criterion that is close enough.

    How close is enough was decided by hand. "Both instrumental" needs no score: both songs are.
    """
    query_features = query.features
    candidate_features = candidate.track.features
    scores = candidate.criterion_scores

    found: list[tuple[float, str]] = []  # (score, reason)

    tempo = scores.get("tempo", 0.0)
    if tempo >= 0.8:
        doubled = _is_tempo_doubled(query_features, candidate_features)
        describe = messages.doubled_tempo if doubled else messages.close_tempo
        found.append((tempo, describe(query_features.bpm, candidate_features.bpm)))

    mood = scores.get("mood", 0.0)
    if _both_instrumental(query_features, candidate_features):
        found.append((mood, messages.BOTH_INSTRUMENTAL))
    elif mood >= 0.9:
        found.append((mood, messages.SIMILAR_MOOD))

    key = scores.get("key", 0.0)
    if key >= 0.6:
        found.append((key, messages.KEYS_MATCH))

    loudness = scores.get("loudness", 0.0)
    if loudness >= 0.85:
        found.append((loudness, messages.SIMILAR_LOUDNESS))

    vector = scores.get("vector", 0.0)
    if vector >= 0.85:
        found.append((vector, messages.SIMILAR_SOUND))

    found.sort(key=lambda pair: -pair[0])
    explanations = [text for _, text in found]

    if len(explanations) < min_count:
        explanations.extend(
            _fallbacks(scores, candidate.total_score, min_count - len(explanations))
        )
    return explanations


def _fallbacks(
    scores: Mapping[str, float],
    total_score: float,
    needed: int,
) -> list[str]:
    """Return general reasons: the total score, then the criteria from the closest one."""
    general = [messages.overall_score(total_score)]
    for name, score in sorted(scores.items(), key=lambda pair: -pair[1]):
        general.append(messages.criterion_score(name, score))
    return general[:needed]

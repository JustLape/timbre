"""How similar two songs are: one number from 0 to 1.

Five criteria compare the songs, each in its own way. Their scores are multiplied by weights, added
up and divided by the sum of the weights, so the result is from 0 to 1 whatever the weights are.

Every criterion is a class with a `name` and one method, `score` (the Strategy pattern). The code
that adds them up goes through a table and does not know how many criteria there are.
"""

import math
from collections.abc import Mapping, Sequence
from typing import Protocol

from . import messages
from .constants import KEY_MAX_STEPS, LOUDNESS_SCALE, TEMPO_SIGMA
from .errors import ErrorCode, TimbreError
from .models import Features, ScoredTrack, Track


class CriterionStrategy(Protocol):
    """One way to compare two songs. The score is from 0 to 1, a higher one means closer."""

    name: str

    def score(self, query: Features, candidate: Features) -> float: ...


def cosine(a: tuple[float, ...], b: tuple[float, ...]) -> float:
    """Return 1 if two vectors point the same way, 0 if they are unrelated, less if opposite.

    A vector of zeros has no direction, so it is not similar to anything: the answer is 0.
    """
    dot = 0.0
    norm_a = 0.0
    norm_b = 0.0
    for x, y in zip(a, b, strict=True):
        dot += x * y
        norm_a += x * x
        norm_b += y * y
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return dot / (math.sqrt(norm_a) * math.sqrt(norm_b))


def parse_camelot(key: str) -> tuple[int, str] | None:
    """Split "8A" into (8, "A"). Anything that is not a Camelot key gives None.

    The number is a place on a wheel of 12, A is minor and B is major. Neighbors go well together.
    """
    text = key.strip().upper()
    if len(text) < 2:
        return None
    number, letter = text[:-1], text[-1]
    if letter not in ("A", "B") or not number.isdecimal():
        return None
    position = int(number)
    if not 1 <= position <= 12:
        return None
    return position, letter


def camelot_steps(a: str, b: str) -> int:
    """Count the steps between two keys on the Camelot wheel: 8A to 9A is 1, 8A to 3B is 6.

    An unknown key counts as KEY_MAX_STEPS away from every other, and that gives a score of 0.
    """
    parsed_a = parse_camelot(a)
    parsed_b = parse_camelot(b)
    if parsed_a is None or parsed_b is None:
        return int(KEY_MAX_STEPS)
    position_a, letter_a = parsed_a
    position_b, letter_b = parsed_b
    distance = abs(position_a - position_b)
    return min(distance, 12 - distance) + (1 if letter_a != letter_b else 0)


class VectorCriterion:
    """How alike the songs sound."""

    name = "vector"

    def score(self, query: Features, candidate: Features) -> float:
        # A cosine can be negative, and rounding can put it just above 1. A score can be neither.
        return min(1.0, max(0.0, cosine(query.vector, candidate.vector)))


class TempoCriterion:
    """How close the tempos are. Half and double tempo count as the same.

    Programs that measure tempo are often wrong by exactly two times.
    """

    name = "tempo"

    def score(self, query: Features, candidate: Features) -> float:
        first, second = query.bpm, candidate.bpm
        delta = min(
            abs(first - second),
            abs(2 * first - second),
            abs(first - 2 * second),
        )
        return math.exp(-((delta / TEMPO_SIGMA) ** 2))


class KeyCriterion:
    """How well the keys go together. If one of them is uncertain, the score is lower."""

    name = "key"

    def score(self, query: Features, candidate: Features) -> float:
        steps = camelot_steps(query.key, candidate.key)
        compatibility = max(0.0, 1.0 - steps / KEY_MAX_STEPS)
        confidence = min(query.key_confidence, candidate.key_confidence)
        return compatibility * confidence


class LoudnessCriterion:
    """How close the loudness is. Unlike in tempo, the difference is not squared."""

    name = "loudness"

    def score(self, query: Features, candidate: Features) -> float:
        delta = abs(query.loudness_lufs - candidate.loudness_lufs)
        return math.exp(-delta / LOUDNESS_SCALE)


class MoodCriterion:
    """1 minus the average difference of the moods that both songs have.

    If they have none in common, there is nothing to measure and the score is 0.
    """

    name = "mood"

    def score(self, query: Features, candidate: Features) -> float:
        shared = set(query.moods) & set(candidate.moods)
        if not shared:
            return 0.0
        total = sum(abs(query.moods[key] - candidate.moods[key]) for key in shared)
        return 1.0 - total / len(shared)


# Every criterion and its default weight. A new criterion needs its class and one line here. The
# weights are approved in the stage I document, only the author may change them.
DEFAULT_CRITERIA: tuple[tuple[CriterionStrategy, float], ...] = (
    (VectorCriterion(), 0.70),
    (TempoCriterion(), 0.10),
    (KeyCriterion(), 0.05),
    (LoudnessCriterion(), 0.05),
    (MoodCriterion(), 0.10),
)
DEFAULT_STRATEGIES = {criterion.name: criterion for criterion, _ in DEFAULT_CRITERIA}
DEFAULT_WEIGHTS = {criterion.name: weight for criterion, weight in DEFAULT_CRITERIA}


def validate_weights(
    weights: Mapping[str, float],
    strategies: Mapping[str, CriterionStrategy],
) -> None:
    """Raise `TimbreError` if a name is unknown, a weight is not from 0 to 1, or all are 0.

    With only zeros there is nothing to sort by, and the total would be divided by zero. A criterion
    without a weight is allowed: it is left out of the total.
    """
    for name, weight in weights.items():
        if name not in strategies:
            known = ", ".join(sorted(strategies))
            raise TimbreError(
                ErrorCode.INVALID_WEIGHT,
                messages.unknown_criterion(name, known),
            )
        if not 0.0 <= weight <= 1.0:
            raise TimbreError(
                ErrorCode.INVALID_WEIGHT,
                messages.weight_out_of_range(name, weight),
            )
    if sum(weights.values()) == 0.0:
        raise TimbreError(
            ErrorCode.ZERO_WEIGHTS,
            messages.ZERO_WEIGHTS,
        )


def score_track(
    query: Track,
    candidate: Track,
    weights: Mapping[str, float],
    strategies: Mapping[str, CriterionStrategy],
) -> ScoredTrack:
    """Score one candidate by every criterion and combine the scores.

    Criteria without a weight are scored too, because an explanation may need them. The weights are
    checked here again, so that no caller can cause a division by zero.
    """
    validate_weights(weights, strategies)
    criterion_scores = {
        name: strategy.score(query.features, candidate.features)
        for name, strategy in strategies.items()
    }
    weighted_sum = sum(weights.get(name, 0.0) * score for name, score in criterion_scores.items())
    return ScoredTrack(
        track=candidate,
        total_score=weighted_sum / sum(weights.values()),
        criterion_scores=criterion_scores,
    )


def score_all(
    query: Track,
    candidates: Sequence[Track],
    weights: Mapping[str, float],
    strategies: Mapping[str, CriterionStrategy],
) -> list[ScoredTrack]:
    """Score every candidate. The order stays the same: the caller sorts."""
    return [score_track(query, candidate, weights, strategies) for candidate in candidates]

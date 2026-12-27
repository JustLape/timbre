"""The numbers and names of the rules, in one place. This module imports nothing.

Most of the numbers are approved in the stage I document, and only the author may change them.
`tests/test_approved_values.py` lists them.
"""

POOL_SIZE = 200  # candidates taken from the catalog
DEFAULT_LIMIT = 10  # results returned
DEFAULT_ARTIST_LIMIT = 1  # songs by the same artist
# The songs are invented by `scripts/seed_catalog.py`: no audio is analyzed yet.
VECTOR_DIM = 256  # numbers in a vector of an invented song
# How many numbers a vector has depends on the model that made it. A new model needs one line here.
VECTOR_SIZES = {"synthetic-v1": VECTOR_DIM}
UNIT_LENGTH_TOLERANCE = 0.001  # the length of a vector is 1, give or take this much
MAX_BPM = 1000.0  # a faster tempo is a mistake in the data
DUPLICATE_COSINE = 0.98  # above this, two songs are the same recording
# Diversity, by the formula called Maximal Marginal Relevance. The two numbers add up to 1.
MMR_RELEVANCE = 0.7  # how much the score counts
MMR_PENALTY = 0.3  # how much similarity to the chosen songs costs
# The tempo difference is squared, the loudness difference is not: at 2 they give 0.895 and 0.717.
TEMPO_SIGMA = 6.0  # exp(-(difference / TEMPO_SIGMA) ** 2)
LOUDNESS_SCALE = 6.0  # exp(-difference / LOUDNESS_SCALE)
KEY_MAX_STEPS = 4.0  # max(0, 1 - steps / KEY_MAX_STEPS), so keys this far apart score 0
INSTRUMENTAL_THRESHOLD = 0.5  # from this value on, a song counts as instrumental
MIN_EXPLANATIONS = 2  # reasons given for every result
MOOD_INSTRUMENTAL = "instrumental"
MOOD_DARK = "dark"

# The owner of the public songs; the word means "shared", and users type it after `--tenant`.
# Everyone sees these songs, and only they can be results. A visitor who has uploaded nothing uses
# this same id, so no code has to handle "no tenant".
SHARED_CATALOG = "bendras"

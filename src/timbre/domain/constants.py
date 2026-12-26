"""Numbers and names used by more than one module. This module imports nothing."""

POOL_SIZE = 200  # candidates taken from the catalog
DEFAULT_LIMIT = 10  # results returned
DEFAULT_ARTIST_LIMIT = 1  # songs by the same artist
VECTOR_DIM = 256  # numbers in a vector of a generated song
# How many numbers a vector has depends on the model that made it. A new model needs one line here.
VECTOR_LENGTHS = {"synthetic-v1": VECTOR_DIM}
UNIT_LENGTH_TOLERANCE = 0.001  # the length of a vector is 1, give or take this much
MAX_BPM = 1000.0  # a faster tempo is a mistake in the data
DUPLICATE_COSINE = 0.98  # above this, two songs are the same recording
MMR_RELEVANCE = 0.7  # diversity: how much the score counts
MMR_PENALTY = 0.3  # diversity: how much similarity to the chosen songs costs
# The tempo difference is squared, the loudness difference is not: at 2 they give 0.895 and 0.717.
TEMPO_SIGMA = 6.0  # exp(-(difference / TEMPO_SIGMA) ** 2)
LOUDNESS_SCALE = 6.0  # exp(-difference / LOUDNESS_SCALE)
KEY_MAX_STEPS = 4.0  # max(0, 1 - steps / KEY_MAX_STEPS)
INSTRUMENTAL_THRESHOLD = 0.5  # from this value on, a song counts as instrumental
MIN_EXPLANATIONS = 2  # reasons given for every result
MOOD_INSTRUMENTAL = "instrumental"
MOOD_DARK = "dark"

# The owner of the public songs. Everyone sees them, and only they can be results. A visitor without
# an account uses this same id, so no code has to handle "no tenant".
SHARED_CATALOG = "bendras"

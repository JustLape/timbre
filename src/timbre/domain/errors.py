"""Errors that the user can fix."""

from enum import StrEnum


class ErrorCode(StrEnum):
    """The names are for code. The values are what the user sees, so they are Lithuanian."""

    TRACK_NOT_FOUND = "DAINA_NERASTA"
    SEVERAL_TRACKS = "KELIOS_DAINOS"
    ZERO_WEIGHTS = "NULINIAI_SVORIAI"
    INVALID_WEIGHT = "NETINKAMAS_SVORIS"
    INVALID_FILTER = "NETINKAMAS_FILTRAS"
    CATALOG_ERROR = "KATALOGO_KLAIDA"


class TimbreError(Exception):
    """Printed as "[DAINA_NERASTA] why"."""

    def __init__(self, code: ErrorCode, message: str) -> None:
        self.code = code
        self.message = message
        super().__init__(f"[{code.value}] {message}")

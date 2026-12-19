"""CrossHair (Z3 symbolic execution) contracts for core validation & security functions.

Run with:
    uv run crosshair check verification/contracts.py
"""

from fractals.fractal_funcs import (
    _PATTERNS,
    ITERATION_RANGES,
    _stroke_width,
    validate_colour,
    validate_settings,
)
from fractals.utils import lsystem
from main import OUTPUT_DIR, _resolve_output_path

_UNSAFE_XML_CHARS = "<>\"'&; \t\r\n=/\\"


def contract_validate_settings(pattern: str, iterations: int) -> bool:
    """
    post: __return__
    """
    try:
        validated_pattern, validated_iter = validate_settings(pattern, iterations)
    except (ValueError, TypeError):
        return (
            pattern not in ITERATION_RANGES
            or isinstance(iterations, bool)
            or not (
                ITERATION_RANGES[pattern][0]
                <= iterations
                <= ITERATION_RANGES[pattern][1]
            )
        )
    lo, hi = ITERATION_RANGES[validated_pattern]
    return validated_pattern == pattern and lo <= validated_iter <= hi


def contract_stroke_width(pattern_idx: int, iterations: int) -> int:
    """
    pre: 0 <= pattern_idx < len(_PATTERNS)
    pre: ITERATION_RANGES[_PATTERNS[pattern_idx]][0] <= iterations <= ITERATION_RANGES[_PATTERNS[pattern_idx]][1]
    post: 1 <= __return__ <= 25
    """
    return _stroke_width(_PATTERNS[pattern_idx], iterations)


def contract_validate_colour(raw: str) -> bool:
    """
    post: __return__
    """
    try:
        cleaned = validate_colour(raw)
    except ValueError:
        return True
    return (
        1 <= len(cleaned) <= 32
        and all(ch not in _UNSAFE_XML_CHARS for ch in cleaned)
        and cleaned.isascii()
    )


def contract_resolve_output_path(raw_name: str) -> bool:
    """
    post: __return__
    """
    try:
        path = _resolve_output_path(raw_name)
    except ValueError:
        return True
    return (
        path.parent == OUTPUT_DIR
        and path.suffix == ".svg"
        and "/" not in path.name
        and "\\" not in path.name
    )


def contract_lsystem_zero_identity(axiom: str) -> str:
    """
    post: __return__ == axiom
    """
    return lsystem(axiom, {"A": "AB", "B": "A"}, 0)


def contract_lsystem_negative_raises(axiom: str, iterations: int) -> bool:
    """
    pre: iterations < 0
    post: __return__
    """
    try:
        lsystem(axiom, {"A": "AB"}, iterations)
    except ValueError:
        return True
    return False

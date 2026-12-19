import colorsys
import re
import secrets
from functools import lru_cache
from html import escape
from pathlib import Path
from typing import Literal, TypedDict

import numpy as np

from . import utils

LENGTH = 1e3
SVG_SIZE_W = SVG_SIZE_H = LENGTH
HALF_SIZE = LENGTH / 2
FIT_TARGET_SIZE = 0.9 * LENGTH

PatternName = Literal["hilbert", "gosper", "peano", "moore", "sierpinski", "dragon"]

_STROKE_DIVISOR: dict[str, int] = {
    "hilbert": 20,
    "gosper": 20,
    "peano": 40,
    "moore": 20,
    "sierpinski": 20,
    "dragon": 20,
}
_PATTERNS: tuple[PatternName, ...] = (
    "hilbert",
    "gosper",
    "peano",
    "moore",
    "sierpinski",
    "dragon",
)

_RANDOM_ITERATION_RANGE: dict[PatternName, tuple[int, int]] = {
    "hilbert": (1, 5),
    "gosper": (2, 3),
    "peano": (1, 3),
    "moore": (1, 3),
    "sierpinski": (3, 6),
    "dragon": (8, 12),
}

# Iteration range exposed to the UI slider and enforced by validation per pattern.
ITERATION_RANGES: dict[PatternName, tuple[int, int]] = {
    "hilbert": (1, 6),
    "gosper": (1, 4),
    "peano": (1, 3),
    "moore": (1, 4),
    "sierpinski": (1, 8),
    "dragon": (1, 14),
}

_COLOUR_RE = re.compile(r"^(?:#[0-9a-fA-F]{3}|#[0-9a-fA-F]{6}|[a-zA-Z]{1,32})$")
_RNG = secrets.SystemRandom()


class FractalSettings(TypedDict):
    pattern: PatternName
    background: str
    colour: str
    iterations: int


def validate_colour(value: str, field_name: str = "colour") -> str:
    cleaned = value.strip()
    if not _COLOUR_RE.fullmatch(cleaned):
        raise ValueError(
            f"Invalid {field_name} {value!r}. Expected a hex code (#rgb or #rrggbb) "
            "or a CSS colour name."
        )
    return cleaned


def validate_settings(pattern: str, iterations: int) -> tuple[PatternName, int]:
    if pattern not in ITERATION_RANGES:
        raise ValueError(
            f"Unknown pattern {pattern!r}. Choose from: {', '.join(_PATTERNS)}"
        )
    lo, hi = ITERATION_RANGES[pattern]
    if isinstance(iterations, bool) or not isinstance(iterations, int):
        raise TypeError("iterations must be an integer")
    if not (lo <= iterations <= hi):
        raise ValueError(
            f"iterations for {pattern!r} must be between {lo} and {hi}, got {iterations}"
        )
    return pattern, iterations  # type: ignore[return-value]


def _random_hex(hue: float | None = None) -> str:
    h = hue if hue is not None else _RNG.random()
    s = _RNG.uniform(0.5, 1.0)
    v = _RNG.uniform(0.35, 0.9)
    r, g, b = colorsys.hsv_to_rgb(h % 1.0, s, v)
    return f"#{round(r * 255):02x}{round(g * 255):02x}{round(b * 255):02x}"


def _fit_points(pts: np.ndarray, target_size: float = FIT_TARGET_SIZE) -> np.ndarray:
    mins = pts.min(axis=0)
    maxs = pts.max(axis=0)
    spans = maxs - mins
    max_span = float(np.max(spans))
    if max_span > 0:
        normalized = (pts - mins) / max_span
        center_norm = (spans / max_span) / 2
        return (normalized - center_norm) * target_size
    return pts - mins


def _stroke_width(pattern: str, iterations: int) -> int:
    pattern, iterations = validate_settings(pattern, iterations)
    return max(1, int(LENGTH / (_STROKE_DIVISOR[pattern] * (iterations + 1))))


@lru_cache(maxsize=64)
def _pattern_points(pattern: str, iterations: int) -> np.ndarray:
    pattern, iterations = validate_settings(pattern, iterations)
    if pattern == "hilbert":
        pts = utils.hilbert(LENGTH, iterations)
    elif pattern == "gosper":
        pts = _fit_points(utils.gosper(LENGTH, iterations))
    elif pattern == "peano":
        pts = utils.peano(LENGTH, iterations)
    elif pattern == "moore":
        pts = utils.moore(LENGTH, iterations)
    elif pattern == "sierpinski":
        pts = _fit_points(utils.sierpinski_arrowhead(LENGTH, iterations))
    elif pattern == "dragon":
        pts = _fit_points(utils.dragon(LENGTH, iterations))
    else:
        raise ValueError(
            f"Unknown pattern {pattern!r}. Choose from: {', '.join(_PATTERNS)}"
        )
    pts.setflags(write=False)
    return pts


def _format_coord(value: float) -> str:
    if abs(value) < 1e-12:
        value = 0.0
    return format(float(value), ".12g")


@lru_cache(maxsize=64)
def _point_string(pattern: str, iterations: int) -> str:
    pts = _pattern_points(pattern, iterations)
    # Same rules as _format_coord, applied to the whole array at once.
    pts = np.where(np.abs(pts) < 1e-12, 0.0, pts).tolist()
    return " ".join(f"{x:.12g},{y:.12g}" for x, y in pts)


def generate(pattern: str, background: str, colour: str, iterations: int) -> str:
    """Return SVG XML string for the given settings."""
    pattern, iterations = validate_settings(pattern, iterations)
    background = escape(validate_colour(background, "background"), quote=True)
    colour = escape(validate_colour(colour, "colour"), quote=True)
    stroke_width = _stroke_width(pattern, iterations)
    points = _point_string(pattern, iterations)
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" '
        f'width="{_format_coord(SVG_SIZE_W)}" height="{_format_coord(SVG_SIZE_H)}" '
        f'viewBox="{_format_coord(-HALF_SIZE)} {_format_coord(-HALF_SIZE)} '
        f'{_format_coord(SVG_SIZE_W)} {_format_coord(SVG_SIZE_H)}">'
        f'<rect x="{_format_coord(-HALF_SIZE)}" y="{_format_coord(-HALF_SIZE)}" '
        f'width="100%" height="100%" fill="{background}" />'
        f'<polyline points="{points}" fill="none" stroke="{colour}" stroke-width="{stroke_width}" />'
        f"</svg>"
    )


def save_svg(file_name: str | Path, svg: str) -> Path:
    """Write SVG XML to disk, creating parent directories if needed."""
    path = Path(file_name)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(svg, encoding="utf-8")
    return path


def random_settings() -> FractalSettings:
    """Return a random set of fractal settings without mutating global RNG state."""
    bg_hue = _RNG.random()
    # Shift hue by 0.3–0.7 so background and pattern colour are always visually distinct
    pattern_hue = (bg_hue + _RNG.uniform(0.3, 0.7)) % 1.0
    background = _random_hex(bg_hue)
    colour = _random_hex(pattern_hue)
    pattern = _RNG.choice(_PATTERNS)
    lo, hi = _RANDOM_ITERATION_RANGE[pattern]
    iterations = _RNG.randint(lo, hi)
    return {
        "pattern": pattern,
        "background": background,
        "colour": colour,
        "iterations": iterations,
    }


def _prompt_colour(prompt: str, field_name: str) -> str:
    while True:
        raw = input(prompt)
        try:
            return validate_colour(raw, field_name)
        except ValueError as exc:
            print(exc)


def fractal(file_name: str | Path) -> Path:
    pattern_labels = " / ".join(p.capitalize() for p in _PATTERNS)
    while True:
        pattern_choice = input(f"Pattern ({pattern_labels}): ").strip().lower()
        if pattern_choice in ITERATION_RANGES:
            break
        print(f"Unknown pattern {pattern_choice!r}. Choose from: {pattern_labels}")

    lo, hi = ITERATION_RANGES[pattern_choice]  # type: ignore[index]
    while True:
        raw_iter = input(f"How many iterations ({lo}–{hi})? ").strip()
        try:
            iterations = int(raw_iter)
            validate_settings(pattern_choice, iterations)
            break
        except ValueError:
            print(f"Please enter an integer between {lo} and {hi}.")

    background_fill = _prompt_colour("Background colour: ", "background")
    pattern_colour = _prompt_colour("Pattern colour: ", "colour")

    while pattern_colour.lower() == background_fill.lower():
        confirm = input("Pattern and background are the same colour. Continue? (y/n): ")
        if confirm.strip().lower() in {"y", "yes"}:
            break
        background_fill = _prompt_colour("Background colour: ", "background")
        pattern_colour = _prompt_colour("Pattern colour: ", "colour")

    svg = generate(pattern_choice, background_fill, pattern_colour, iterations)
    return save_svg(file_name, svg)


def random_fractal(file_name: str | Path) -> Path:
    s = random_settings()
    svg = generate(s["pattern"], s["background"], s["colour"], s["iterations"])
    return save_svg(file_name, svg)

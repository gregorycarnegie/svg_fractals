import itertools
import math
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient
from hypothesis import given, settings
from hypothesis import strategies as st
from hypothesis.extra import numpy as hnp

from app import app
from fractals.fractal_funcs import (
    HALF_SIZE,
    ITERATION_RANGES,
    _fit_points,
    _pattern_points,
    _stroke_width,
    generate,
    validate_colour,
)
from fractals.utils import _turtle, lsystem
from main import OUTPUT_DIR, _resolve_output_path

client = TestClient(app)

ALL_STATES = [
    (pattern, iterations)
    for pattern, (lo, hi) in ITERATION_RANGES.items()
    for iterations in range(lo, hi + 1)
]

_FORBIDDEN_XML_CHARS = set("<>\"'&; \t\r\n=/")


# ---------------------------------------------------------------------------
# 1. Exhaustive Finite-State Verification (all 39 reachable states)
# ---------------------------------------------------------------------------


def test_exhaustive_state_count_matches_iteration_ranges():
    expected = sum(hi - lo + 1 for lo, hi in ITERATION_RANGES.values())
    assert len(ALL_STATES) == expected == 39


@pytest.mark.parametrize("pattern,iterations", ALL_STATES)
def test_exhaustive_geometry_and_stroke_bounds(pattern, iterations):
    pts = _pattern_points(pattern, iterations)
    sw = _stroke_width(pattern, iterations)

    assert pts.ndim == 2 and pts.shape[1] == 2
    assert len(pts) >= 2
    assert np.isfinite(pts).all()
    assert sw >= 1

    # Stroke-inclusive containment inside the [-500, 500] viewBox
    assert float(pts.min()) - sw / 2 >= -HALF_SIZE
    assert float(pts.max()) + sw / 2 <= HALF_SIZE

    # Bounding box is centered at the origin
    center = (pts.min(axis=0) + pts.max(axis=0)) / 2
    assert np.allclose(center, [0.0, 0.0], atol=1e-6)

    # No degenerate zero-length segments
    diffs = np.diff(pts, axis=0)
    lengths = np.linalg.norm(diffs, axis=1)
    assert np.all(lengths > 1e-9)

    # Pattern-specific exact mathematical invariants
    if pattern == "sierpinski":
        assert len(pts) == 3**iterations + 1
        assert np.allclose(lengths, lengths[0], rtol=1e-6)
    elif pattern == "dragon":
        assert len(pts) == 2**iterations + 1
        assert np.allclose(lengths, lengths[0], rtol=1e-6)

    if pattern in {"hilbert", "peano", "moore", "dragon"}:
        # Every segment is strictly axis-aligned (dx == 0 or dy == 0)
        assert np.all(np.isclose(diffs[:, 0], 0.0) | np.isclose(diffs[:, 1], 0.0))


@pytest.mark.parametrize("pattern,bounds", list(ITERATION_RANGES.items()))
def test_exhaustive_vertex_count_strictly_increases(pattern, bounds):
    lo, hi = bounds
    counts = [len(_pattern_points(pattern, it)) for it in range(lo, hi + 1)]
    assert all(a < b for a, b in itertools.pairwise(counts))


@pytest.mark.parametrize("pattern,iterations", ALL_STATES)
def test_exhaustive_svg_xml_validity(pattern, iterations):
    svg = generate(pattern, "#1a1a2e", "#5b8dee", iterations)
    root = ET.fromstring(svg)
    assert root.tag == "{http://www.w3.org/2000/svg}svg"
    polyline = root.find("{http://www.w3.org/2000/svg}polyline")
    assert polyline is not None
    rendered_points = polyline.attrib["points"].split(" ")
    assert len(rendered_points) == len(_pattern_points(pattern, iterations))
    assert int(polyline.attrib["stroke-width"]) == _stroke_width(pattern, iterations)


# ---------------------------------------------------------------------------
# 2. Hypothesis Property-Based Tests
# ---------------------------------------------------------------------------

_FINITE_FLOATS = st.floats(
    min_value=-1e4, max_value=1e4, allow_nan=False, allow_infinity=False
)


@given(
    pts=hnp.arrays(
        dtype=np.float64,
        shape=st.tuples(st.integers(min_value=1, max_value=64), st.just(2)),
        elements=_FINITE_FLOATS,
    ),
    target=st.floats(
        min_value=1.0, max_value=1e4, allow_nan=False, allow_infinity=False
    ),
)
def test_property_fit_points_invariants(pts, target):
    fitted = _fit_points(pts, target_size=target)

    assert fitted.shape == pts.shape
    assert np.isfinite(fitted).all()

    mins = fitted.min(axis=0)
    maxs = fitted.max(axis=0)
    spans = maxs - mins

    # Centered at origin
    assert np.allclose((mins + maxs) / 2, [0.0, 0.0], atol=1e-6)
    # Contained inside [-target/2, target/2]
    assert float(mins.min()) >= -target / 2 - 1e-6
    assert float(maxs.max()) <= target / 2 + 1e-6

    orig_spans = pts.max(axis=0) - pts.min(axis=0)
    orig_max = float(orig_spans.max())
    if orig_max > 1e-9:
        assert math.isclose(float(spans.max()), target, rel_tol=1e-6, abs_tol=1e-6)
        if orig_spans[0] > 1e-6 and orig_spans[1] > 1e-6:
            assert math.isclose(
                float(spans[0] / spans[1]),
                float(orig_spans[0] / orig_spans[1]),
                rel_tol=1e-5,
            )


@given(
    pts=hnp.arrays(
        dtype=np.float64,
        shape=st.tuples(st.integers(min_value=2, max_value=32), st.just(2)),
        elements=st.floats(
            min_value=-1e3, max_value=1e3, allow_nan=False, allow_infinity=False
        ),
    ),
    shift_x=st.floats(
        min_value=-1e3, max_value=1e3, allow_nan=False, allow_infinity=False
    ),
    shift_y=st.floats(
        min_value=-1e3, max_value=1e3, allow_nan=False, allow_infinity=False
    ),
    scale=st.floats(
        min_value=0.1, max_value=1e3, allow_nan=False, allow_infinity=False
    ),
)
def test_property_fit_points_translation_and_scale_invariance(
    pts, shift_x, shift_y, scale
):
    if float((pts.max(axis=0) - pts.min(axis=0)).max()) < 1e-4:
        return
    base = _fit_points(pts, target_size=900.0)
    transformed = _fit_points(
        pts * scale + np.array([shift_x, shift_y]), target_size=900.0
    )
    assert np.allclose(base, transformed, atol=1e-4, rtol=1e-4)


@given(raw=st.text(max_size=64))
def test_property_validate_colour_never_accepts_unsafe_chars(raw):
    try:
        cleaned = validate_colour(raw)
    except ValueError:
        return
    assert cleaned
    assert not any(ch in _FORBIDDEN_XML_CHARS for ch in cleaned)
    assert cleaned.isascii()


@given(raw=st.text(max_size=64))
def test_property_resolve_output_path_never_escapes_output_dir(raw):
    try:
        resolved = _resolve_output_path(raw)
    except ValueError:
        return
    assert resolved.parent == OUTPUT_DIR
    assert resolved.suffix == ".svg"
    assert "/" not in resolved.name and "\\" not in resolved.name
    assert Path(resolved).resolve().parent == OUTPUT_DIR.resolve()


@given(
    axiom=st.text(alphabet="AB", min_size=1, max_size=6),
    rule_a=st.text(alphabet="AB", min_size=1, max_size=3),
    rule_b=st.text(alphabet="AB", min_size=1, max_size=3),
    m=st.integers(min_value=0, max_value=3),
    n=st.integers(min_value=0, max_value=3),
)
def test_property_lsystem_composition(axiom, rule_a, rule_b, m, n):
    rules = {"A": rule_a, "B": rule_b}
    assert lsystem(axiom, rules, 0) == axiom
    composed = lsystem(lsystem(axiom, rules, m), rules, n)
    assert composed == lsystem(axiom, rules, m + n)


@given(
    seq=st.text(alphabet="F+_X", max_size=80),
    step=st.floats(
        min_value=0.1, max_value=100.0, allow_nan=False, allow_infinity=False
    ),
    turns=st.integers(min_value=2, max_value=12),
)
def test_property_turtle_point_count_and_step_lengths(seq, step, turns):
    theta = 2 * math.pi / turns
    pts = _turtle(seq, step, theta, "F")
    expected_steps = seq.count("F")
    assert pts.shape == (expected_steps + 1, 2)
    assert np.isfinite(pts).all()
    if expected_steps > 0:
        seg_lengths = np.linalg.norm(np.diff(pts, axis=0), axis=1)
        assert np.allclose(seg_lengths, step, rtol=1e-6)


@settings(max_examples=50, deadline=None)
@given(
    pattern=st.one_of(
        st.sampled_from(list(ITERATION_RANGES)),
        st.text(max_size=16),
    ),
    background=st.text(max_size=24),
    colour=st.text(max_size=24),
    iterations=st.integers(min_value=-10, max_value=30),
)
def test_property_api_generate_never_returns_500(
    pattern, background, colour, iterations
):
    res = client.post(
        "/generate",
        json={
            "pattern": pattern,
            "background": background,
            "colour": colour,
            "iterations": iterations,
        },
    )
    assert res.status_code in {200, 422}

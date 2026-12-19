import random
import re
import xml.etree.ElementTree as ET

import numpy as np
import pytest

import main
from fractals.fractal_funcs import (
    HALF_SIZE,
    ITERATION_RANGES,
    _fit_points,
    _pattern_points,
    fractal,
    generate,
    random_fractal,
    random_settings,
    save_svg,
    validate_colour,
)
from main import _resolve_output_path

# --- generate ---


@pytest.mark.parametrize("pattern", list(ITERATION_RANGES))
def test_generate_valid_svg_for_all_patterns(pattern):
    lo, _ = ITERATION_RANGES[pattern]
    svg = generate(pattern, "#1a1a2e", "#5b8dee", lo)
    root = ET.fromstring(svg)
    assert root.tag == "{http://www.w3.org/2000/svg}svg"
    rect = root.find("{http://www.w3.org/2000/svg}rect")
    polyline = root.find("{http://www.w3.org/2000/svg}polyline")
    assert rect is not None and rect.attrib["fill"] == "#1a1a2e"
    assert polyline is not None and polyline.attrib["stroke"] == "#5b8dee"
    assert polyline.attrib["points"]


@pytest.mark.parametrize("pattern,bounds", list(ITERATION_RANGES.items()))
def test_pattern_points_fit_inside_viewbox_at_min_and_max(pattern, bounds):
    for iterations in bounds:
        pts = _pattern_points(pattern, iterations)
        assert float(pts.min()) >= -HALF_SIZE
        assert float(pts.max()) <= HALF_SIZE


def test_generate_unknown_pattern_raises():
    with pytest.raises(ValueError, match="Unknown pattern"):
        generate("ellipses", "white", "black", 1)


@pytest.mark.parametrize("bad_iter", [0, -1, 99])
def test_generate_out_of_range_iterations_raises(bad_iter):
    with pytest.raises(ValueError, match="iterations"):
        generate("hilbert", "#000000", "#ffffff", bad_iter)


@pytest.mark.parametrize(
    "bad_colour", ["", "red; evil", '" onclick="alert(1)', "#12345"]
)
def test_generate_invalid_colour_raises(bad_colour):
    with pytest.raises(ValueError, match="Invalid"):
        generate("hilbert", bad_colour, "#ffffff", 1)


@pytest.mark.parametrize("colour", ["#fff", "#1a1a2e", "white", "rebeccapurple"])
def test_validate_colour_accepts_hex_and_css_names(colour):
    assert validate_colour(colour) == colour


# --- _fit_points ---


def test_fit_points_centers_and_scales_to_target():
    pts = np.array([[10.0, 20.0], [50.0, 40.0]])
    fitted = _fit_points(pts, target_size=100.0)
    assert np.allclose((fitted.min(axis=0) + fitted.max(axis=0)) / 2, [0.0, 0.0])
    spans = fitted.max(axis=0) - fitted.min(axis=0)
    assert np.isclose(spans.max(), 100.0)
    assert np.isclose(spans[0] / spans[1], 2.0)


def test_fit_points_handles_degenerate_single_point():
    pts = np.array([[5.0, -3.0]])
    fitted = _fit_points(pts, target_size=100.0)
    assert np.allclose(fitted, [[0.0, 0.0]])


# --- random_settings ---


def test_random_settings_returns_valid_values():
    hex_re = re.compile(r"^#[0-9a-f]{6}$")
    for _ in range(25):
        s = random_settings()
        assert s["pattern"] in ITERATION_RANGES
        lo, hi = ITERATION_RANGES[s["pattern"]]
        assert lo <= s["iterations"] <= hi
        assert hex_re.fullmatch(s["background"])
        assert hex_re.fullmatch(s["colour"])
        assert s["background"] != s["colour"]


def test_random_settings_does_not_mutate_global_random_state():
    random.seed(12345)
    expected = random.random()
    random.seed(12345)
    random_settings()
    assert random.random() == expected


# --- file saving & CLI path resolution ---


def test_save_svg_creates_parent_directories(tmp_path):
    target = tmp_path / "nested" / "dir" / "out.svg"
    svg = generate("hilbert", "white", "black", 1)
    saved = save_svg(target, svg)
    assert saved == target
    assert target.read_text(encoding="utf-8") == svg


def test_random_fractal_writes_valid_svg(tmp_path):
    target = tmp_path / "random.svg"
    saved = random_fractal(target)
    assert saved == target
    root = ET.fromstring(target.read_text(encoding="utf-8"))
    assert root.tag == "{http://www.w3.org/2000/svg}svg"


def test_resolve_output_path_sanitizes_name():
    assert _resolve_output_path("my_art").as_posix() == "svgs/my_art.svg"
    assert _resolve_output_path("my_art.svg").as_posix() == "svgs/my_art.svg"
    assert _resolve_output_path("../escape").as_posix() == "svgs/escape.svg"


@pytest.mark.parametrize("bad_name", ["", "   ", ".", "..", ".svg"])
def test_resolve_output_path_rejects_empty_names(bad_name):
    with pytest.raises(ValueError):
        _resolve_output_path(bad_name)


def test_fractal_cli_retries_invalid_inputs_and_saves(tmp_path, monkeypatch):
    responses = iter(
        [
            "unknown",
            "dragon",
            "not-a-number",
            "99",
            "3",
            "bad colour!",
            "#111111",
            "#111111",
            "n",
            "#111111",
            "#ff5500",
        ]
    )
    monkeypatch.setattr("builtins.input", lambda _prompt="": next(responses))
    target = tmp_path / "dragon.svg"

    saved = fractal(target)

    assert saved == target
    svg = target.read_text(encoding="utf-8")
    root = ET.fromstring(svg)
    assert root.tag == "{http://www.w3.org/2000/svg}svg"
    rect = root.find("{http://www.w3.org/2000/svg}rect")
    polyline = root.find("{http://www.w3.org/2000/svg}polyline")
    assert rect is not None and rect.attrib["fill"] == "#111111"
    assert polyline is not None and polyline.attrib["stroke"] == "#ff5500"


def test_fractal_cli_allows_same_colour_when_confirmed(tmp_path, monkeypatch):
    responses = iter(["hilbert", "1", "white", "white", "yes"])
    monkeypatch.setattr("builtins.input", lambda _prompt="": next(responses))
    target = tmp_path / "same.svg"

    saved = fractal(target)

    assert saved == target
    root = ET.fromstring(target.read_text(encoding="utf-8"))
    assert root.tag == "{http://www.w3.org/2000/svg}svg"


def test_main_run_random_mode_retries_empty_name(tmp_path, monkeypatch, capsys):
    responses = iter(["   ", "demo_random", "yes"])
    monkeypatch.setattr("builtins.input", lambda _prompt="": next(responses))
    monkeypatch.setattr(main, "OUTPUT_DIR", tmp_path)

    main.run()

    out_file = tmp_path / "demo_random.svg"
    assert out_file.exists()
    assert "Saved SVG to" in capsys.readouterr().out


def test_main_run_manual_mode(tmp_path, monkeypatch):
    responses = iter(["manual_art.svg", "no", "sierpinski", "2", "black", "white"])
    monkeypatch.setattr("builtins.input", lambda _prompt="": next(responses))
    monkeypatch.setattr(main, "OUTPUT_DIR", tmp_path)

    main.run()

    out_file = tmp_path / "manual_art.svg"
    assert out_file.exists()
    root = ET.fromstring(out_file.read_text(encoding="utf-8"))
    assert root.tag == "{http://www.w3.org/2000/svg}svg"

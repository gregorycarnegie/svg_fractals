"""Machine-checked SMT proofs over unbounded reals, integers, and strings using Z3."""

import z3

from fractals.fractal_funcs import (
    _STROKE_DIVISOR,
    FIT_TARGET_SIZE,
    HALF_SIZE,
    LENGTH,
)


def _assert_proved(solver: z3.Solver) -> None:
    result = solver.check()
    assert result == z3.unsat, (
        f"Theorem falsified! Counterexample:\n{solver.model()}"
        if result == z3.sat
        else f"Solver returned {result}"
    )


def test_z3_proof_fit_points_centering_containment_and_aspect_ratio():
    """Prove _fit_points invariants over ALL real bounding boxes and targets > 0."""
    xmin, xmax, ymin, ymax = z3.Reals("xmin xmax ymin ymax")
    x, y, target = z3.Reals("x y target")

    span_x = xmax - xmin
    span_y = ymax - ymin
    max_span = z3.If(span_x >= span_y, span_x, span_y)

    # Exact algebraic model of _fit_points
    def fit_x(u):
        return ((u - xmin) / max_span - (span_x / max_span) / 2) * target

    def fit_y(v):
        return ((v - ymin) / max_span - (span_y / max_span) / 2) * target

    fx_min, fx_max, fx = fit_x(xmin), fit_x(xmax), fit_x(x)
    fy_min, fy_max, fy = fit_y(ymin), fit_y(ymax), fit_y(y)

    s = z3.Solver()
    # Preconditions: valid non-degenerate bounding box, (x, y) inside box, target > 0
    s.add(xmin <= x, x <= xmax)
    s.add(ymin <= y, y <= ymax)
    s.add(max_span > 0)
    s.add(target > 0)

    # Negate conjunction of all four theorems — UNSAT proves all hold universally
    centered = z3.And((fx_min + fx_max) / 2 == 0, (fy_min + fy_max) / 2 == 0)
    contained = z3.And(
        fx >= -target / 2,
        fx <= target / 2,
        fy >= -target / 2,
        fy <= target / 2,
    )
    new_span_x = fx_max - fx_min
    new_span_y = fy_max - fy_min
    exact_fit = z3.If(new_span_x >= new_span_y, new_span_x, new_span_y) == target
    preserves_aspect = new_span_x * span_y == new_span_y * span_x

    s.add(z3.Not(z3.And(centered, contained, exact_fit, preserves_aspect)))
    _assert_proved(s)


def test_z3_proof_stroke_width_bounds_and_no_div_by_zero():
    """Prove _stroke_width denominator is always > 0 and width is always in [1, 25]."""
    iterations = z3.Int("iterations")
    divisor = z3.Int("divisor")

    divisors = sorted(set(_STROKE_DIVISOR.values()))
    denom = divisor * (iterations + 1)
    # Integer division of LENGTH (1000) by positive denom, clamped below by 1
    raw_width = int(LENGTH) / denom
    stroke_width = z3.If(raw_width < 1, 1, raw_width)

    s = z3.Solver()
    s.add(iterations >= 1)
    s.add(z3.Or(*[divisor == d for d in divisors]))

    theorem = z3.And(denom > 0, stroke_width >= 1, stroke_width <= 25)
    s.add(z3.Not(theorem))
    _assert_proved(s)


def test_z3_proof_fitted_curves_never_clip_viewbox_with_stroke():
    """Prove any curve fitted to FIT_TARGET_SIZE with stroke_width <= 25 fits in viewBox."""
    coord = z3.Real("coord")
    stroke_width = z3.Real("stroke_width")

    s = z3.Solver()
    s.add(coord >= -FIT_TARGET_SIZE / 2, coord <= FIT_TARGET_SIZE / 2)
    s.add(stroke_width >= 1, stroke_width <= 25)

    theorem = z3.And(
        coord - stroke_width / 2 >= -HALF_SIZE,
        coord + stroke_width / 2 <= HALF_SIZE,
    )
    s.add(z3.Not(theorem))
    _assert_proved(s)


def test_z3_proof_colour_regex_prevents_xml_injection():
    """Using Z3 string/regex theory, prove no accepted colour can contain unsafe chars."""
    col = z3.String("col")

    hex_digit = z3.Union(z3.Range("0", "9"), z3.Range("a", "f"), z3.Range("A", "F"))
    alpha = z3.Union(z3.Range("a", "z"), z3.Range("A", "Z"))

    hex3 = z3.Concat(z3.Re("#"), hex_digit, hex_digit, hex_digit)
    hex6 = z3.Concat(
        z3.Re("#"), hex_digit, hex_digit, hex_digit, hex_digit, hex_digit, hex_digit
    )
    css_name = z3.Loop(alpha, 1, 32)
    colour_re = z3.Union(hex3, hex6, css_name)

    forbidden = list("<>\"'&; \t\r\n=/\\")

    s = z3.Solver()
    s.add(z3.InRe(col, colour_re))
    s.add(
        z3.Or(
            z3.Length(col) == 0,
            z3.Length(col) > 32,
            *[z3.Contains(col, z3.StringVal(ch)) for ch in forbidden],
        )
    )
    _assert_proved(s)


def test_z3_proof_peano_denominator_inductively_positive():
    """Prove by induction in Z3 that 3^n - 1 >= 2 > 0 for all n >= 1."""
    # Base case: n = 1 -> p = 3^1 = 3 -> p - 1 >= 2
    s_base = z3.Solver()
    p1 = z3.Int("p1")
    s_base.add(p1 == 3)
    s_base.add(z3.Not(p1 - 1 >= 2))
    _assert_proved(s_base)

    # Inductive step: p_n >= 3 => p_{n+1} = 3 * p_n >= 3 and p_{n+1} - 1 >= 2
    s_step = z3.Solver()
    p_n = z3.Int("p_n")
    p_next = 3 * p_n
    s_step.add(p_n >= 3)
    s_step.add(z3.Not(z3.And(p_next >= 3, p_next - 1 >= 2)))
    _assert_proved(s_step)


def test_z3_proof_hilbert_and_peano_initial_points_inside_canvas():
    """Prove analytical starting coordinates for Hilbert and Peano stay inside canvas for all n >= 1."""
    # Hilbert: h = 2^(-n) satisfies 0 < h <= 1/2
    h = z3.Real("h")
    hilbert_x = LENGTH * (h / 2 - z3.Q(1, 2))
    hilbert_y = LENGTH * (z3.Q(1, 2) - h / 2)

    s_hilbert = z3.Solver()
    s_hilbert.add(h > 0, h <= z3.Q(1, 2))
    s_hilbert.add(
        z3.Not(
            z3.And(
                hilbert_x > -HALF_SIZE,
                hilbert_x < 0,
                hilbert_y > 0,
                hilbert_y < HALF_SIZE,
            )
        )
    )
    _assert_proved(s_hilbert)

    # Peano: start coordinate 0.5 * 0.95 * LENGTH = 475, max stroke width = 1000/(40*2) = 12.5
    peano_coord = z3.Q(1, 2) * z3.Q(95, 100) * int(LENGTH)
    peano_max_sw = z3.Q(int(LENGTH), 40 * 2)
    s_peano = z3.Solver()
    s_peano.add(
        z3.Not(
            z3.And(
                peano_coord + peano_max_sw / 2 <= HALF_SIZE,
                -peano_coord - peano_max_sw / 2 >= -HALF_SIZE,
            )
        )
    )
    _assert_proved(s_peano)

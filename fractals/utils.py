import re

import numpy as np

_FULL_TURN = 2 * np.pi


def lsystem(axioms: str, rules: dict[str, str], iterations: int) -> str:
    if iterations < 0:
        raise ValueError("iterations must be >= 0")
    # Multi-char keys could never match a single character, so dropping them keeps behaviour.
    table = str.maketrans({k: v for k, v in rules.items() if len(k) == 1})
    for _ in range(iterations):
        axioms = axioms.translate(table)
    return axioms


def _validate_order(order: int) -> None:
    if order < 1:
        raise ValueError("order must be >= 1")


def reduce_instructions(
    x: float | np.float64,
    y: float | np.float64,
    z: np.ndarray,
    mult: tuple[tuple[int, str], ...],
    constant: float,
    sequence: str,
    theta: float,
    c: tuple[float, float],
    dtype: type,
) -> np.ndarray:
    for length, replacement in reversed(mult):
        sequence = sequence.replace("F" * length, replacement)

    walked = _walk(
        sequence,
        theta,
        {char: constant * length for length, char in mult},
        _reduce_vectors(theta, c, dtype),
        lambda a: np.array([_reduce_vector(v, c, dtype) for v in a]).reshape(-1, 2),
        0.0,
        x,
        y,
    )
    return np.concatenate((z, walked[1:]))


def generate_sequence(
    a0: str,
    a: str,
    b: str,
    axiom_a: str,
    axiom_b: str,
    x: float,
    y: float,
    order: int,
) -> tuple[str, np.ndarray]:
    sequence = lsystem(a0, {a: axiom_a, b: axiom_b}, order)
    sequence = re.sub("[+_][_+]", "", sequence)
    return re.sub(f"[{a}{b}]", "", sequence), np.array([[x, y]])


def _direction_count(theta: float) -> int | None:
    count = _FULL_TURN / theta
    rounded = round(float(count))
    if rounded > 0 and np.isclose(count, rounded):
        return rounded
    return None


def _reduce_vector(
    angle: float, c: tuple[float, float], dtype: type
) -> tuple[float, float]:
    if c[0]:
        dx, dy = np.cos(angle), -np.sin(angle)
    else:
        dx, dy = np.sin(angle), -np.cos(angle)
    if dtype in {int, np.int_}:
        return float(round(dx)), float(round(dy))
    return float(dx), float(dy)


def _reduce_vectors(
    theta: float, c: tuple[float, float], dtype: type
) -> tuple[tuple[float, float], ...] | None:
    count = _direction_count(theta)
    if count is None:
        return None
    angles = np.arange(count) * theta
    if c[0]:
        vectors = np.column_stack((np.cos(angles), -np.sin(angles)))
    else:
        vectors = np.column_stack((np.sin(angles), -np.cos(angles)))
    if dtype in {int, np.int_}:
        vectors = np.rint(vectors)
    return tuple((float(dx), float(dy)) for dx, dy in vectors)


def _turtle_vectors(
    theta: float, start_angle: float
) -> tuple[tuple[float, float], ...] | None:
    count = _direction_count(theta)
    if count is None:
        return None
    angles = start_angle + np.arange(count) * theta
    return tuple(
        (float(dx), float(dy))
        for dx, dy in np.column_stack((np.cos(angles), np.sin(angles)))
    )


def _walk(
    sequence: str,
    theta: float,
    widths: dict[str, float],
    vectors: tuple[tuple[float, float], ...] | None,
    angle_vectors,
    start_angle: float,
    x: float,
    y: float,
) -> np.ndarray:
    """Walk the turtle in NumPy: "+"/"_" turn by theta, each widths char draws.

    Returns [[x, y], one point per draw char]. Cumulative sums run in sequence
    order, so results match an add-as-you-go Python loop bit for bit.
    """
    codes = np.frombuffer(sequence.encode("ascii"), dtype=np.uint8)
    turns = (codes == ord("+")).astype(np.int64) - (codes == ord("_"))
    lengths = np.zeros(256)
    is_draw = np.zeros(256, dtype=bool)
    for ch, width in widths.items():
        lengths[ord(ch)] = width
        is_draw[ord(ch)] = True
    draw = is_draw[codes]
    if vectors is not None:
        deltas = np.asarray(vectors)[np.cumsum(turns)[draw] % len(vectors)]
    else:
        angles = np.cumsum(np.concatenate(([start_angle], turns * theta)))[1:]
        deltas = angle_vectors(angles[draw])
    steps = lengths[codes][draw, None] * deltas
    return np.cumsum(np.vstack(([[x, y]], steps)), axis=0)


def _turtle(
    sequence: str, step: float, theta: float, draw_chars: str, start_angle: float = 0.0
) -> np.ndarray:
    return _walk(
        sequence,
        theta,
        dict.fromkeys(draw_chars, step),
        _turtle_vectors(theta, start_angle),
        lambda a: np.column_stack((np.cos(a), np.sin(a))),
        start_angle,
        0.0,
        0.0,
    )


def hilbert(step_length: float, order: int) -> np.ndarray:
    _validate_order(order)
    constant = step_length * (pow(0.5, order))
    x, y = (
        step_length * (pow(0.5, order + 1) - 0.5),
        step_length * (0.5 - pow(0.5, order + 1)),
    )
    sequence, z = generate_sequence(
        "A", "A", "B", "+BF_AFA_FB+", "_AF+BFB+FA_", x, y, order
    )
    return reduce_instructions(
        x,
        y,
        z,
        ((1, "A"), (2, "B"), (3, "C")),
        constant,
        sequence,
        0.5 * np.pi,
        (1, 0),
        int,
    )


def sierpinski_arrowhead(step_length: float, order: int) -> np.ndarray:
    _validate_order(order)
    step = step_length / pow(2, order)
    start_angle = np.pi / 3 if order % 2 else 0.0
    sequence = lsystem("A", {"A": "B_A_B", "B": "A+B+A"}, order)
    return _turtle(sequence, step, np.pi / 3, "AB", start_angle)


def dragon(step_length: float, order: int) -> np.ndarray:
    _validate_order(order)
    step = step_length * pow(2, -order / 2)
    sequence = lsystem("F", {"F": "F+G", "G": "F_G"}, order)
    return _turtle(sequence, step, np.pi / 2, "FG")


def gosper(
    step_length: float, order: int, x: float = 0.0, y: float = 0.0
) -> np.ndarray:
    _validate_order(order)
    constant = step_length / pow(7, order / 2)
    z = np.array([[x, y]])
    sequence = lsystem("A", {"A": "A_B__B+A++AA+B_", "B": "+A_BB__B_A++A+B"}, order)
    sequence = re.sub("[AB]", "F", sequence)
    return reduce_instructions(
        x,
        y,
        z,
        ((1, "A"), (2, "B"), (3, "C")),
        constant,
        sequence,
        np.pi / 3,
        (0, 1),
        float,
    )


def peano(step_length: float, order: int) -> np.ndarray:
    _validate_order(order)
    constant = 0.95 * step_length / (pow(3, order) - 1)
    x = y = 0.5 * step_length * 0.95
    sequence, z = generate_sequence(
        "L", "L", "R", "LFRFL_F_RFLFR+F+LFRFL", "RFLFR+F+LFRFL_F_RFLFR", x, y, order
    )
    return reduce_instructions(
        x,
        y,
        z,
        ((1, "A"), (2, "B"), (5, "C")),
        constant,
        sequence,
        0.5 * np.pi,
        (0, 1),
        int,
    )


def moore(step_length: float, order: int) -> np.ndarray:
    _validate_order(order)
    constant = step_length / (pow(2, order + 1))
    x, y = -constant * 0.5, (step_length - constant) * 0.5
    sequence, z = generate_sequence(
        "LFL+F+LFL", "L", "R", "_RF+LFL+FR_", "+LF_RFR_FL+", x, y, order
    )
    return reduce_instructions(
        x,
        y,
        z,
        ((1, "A"), (2, "B"), (3, "C")),
        constant,
        sequence,
        0.5 * np.pi,
        (0, 1),
        int,
    )

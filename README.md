# SVG Fractals

[![Python >=3.12](https://img.shields.io/badge/python-%3E%3D3.12-blue)](https://www.python.org/)
[![Built with uv](https://img.shields.io/badge/built%20with-uv-5C6BC0)](https://docs.astral.sh/uv/)
[![Output: SVG](https://img.shields.io/badge/output-SVG-brightgreen)](https://www.w3.org/Graphics/SVG/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

Generate SVG artwork from classic space-filling and recursive fractals. Choose a pattern, colours, and iteration depth — or hit Randomise and let the generator decide.

![Example SVG fractal](svgs/example.svg)

## Patterns

- Hilbert curve
- Gosper curve
- Peano curve
- Moore curve
- Sierpinski arrowhead curve
- Dragon curve

## Installation

```powershell
uv sync
```

## Usage

### Web UI (recommended)

```powershell
uv run python app.py
```

Then open `http://127.0.0.1:8000`. Pick a pattern, adjust colours and iterations, and preview the SVG in real time. Use **Randomise** to generate a random combination, or **Download SVG** to save the result.

### CLI

```powershell
uv run python main.py
```

Prompts for a file name and whether to use random mode. SVG files are written to `svgs/`.

### Tests, Verification, Linting & Type Checking

```powershell
uv run pytest
uv run crosshair check verification/contracts.py
uv run ruff check .
uv run ruff format --check .
uv run ty check
```

## Project structure

```
app.py                    Web UI and API (FastAPI)
main.py                   CLI entry point
fractals/
  fractal_funcs.py        SVG generation, validation, and public API
  utils.py                L-system engine and geometry helpers
static/
  index.html              Web UI markup
  styles.css              Web UI styles
  app.js                  Web UI client logic
verification/
  contracts.py            CrossHair (Z3) symbolic execution contracts
tests/
  test_app.py             Tests for FastAPI endpoints and validation
  test_fractal_funcs.py   Tests for SVG generation, bounds, and CLI helpers
  test_utils.py           Tests for L-system and fractal generators
  test_verification.py    Exhaustive (39-state) & Hypothesis property tests
  test_z3_proofs.py       Unbounded Z3 SMT mathematical proofs
svgs/
  example.svg             Example output
```

## License

MIT — see [LICENSE](LICENSE).

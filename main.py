from pathlib import Path

from fractals import fractal, random_fractal

OUTPUT_DIR = Path("svgs")


def _resolve_output_path(raw_name: str) -> Path:
    cleaned = Path(raw_name.strip()).name
    if cleaned.lower().endswith(".svg"):
        cleaned = cleaned[:-4]
    if not cleaned or cleaned in {".", ".."}:
        raise ValueError("Please provide a valid file name.")
    return OUTPUT_DIR / f"{cleaned}.svg"


def run() -> None:
    while True:
        raw_name = input("Please type the name of your file: ")
        try:
            output_path = _resolve_output_path(raw_name)
            break
        except ValueError as exc:
            print(exc)

    choice = input("Print a random pattern (Yes/No?): ").strip().lower()
    if choice in {"y", "yes"}:
        saved = random_fractal(output_path)
    else:
        saved = fractal(output_path)
    print(f"Saved SVG to {saved}")


if __name__ == "__main__":
    run()

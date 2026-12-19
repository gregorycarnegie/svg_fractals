import json
from pathlib import Path

import uvicorn
from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, field_validator, model_validator

from fractals.fractal_funcs import (
    ITERATION_RANGES,
    PatternName,
    generate,
    random_settings,
    validate_colour,
    validate_settings,
)

STATIC_DIR = Path(__file__).resolve().parent / "static"
INDEX_HTML = (
    (STATIC_DIR / "index.html")
    .read_text(encoding="utf-8")
    .replace("__ITER_RANGES__", json.dumps(ITERATION_RANGES))
)

app = FastAPI()
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


class GenerateRequest(BaseModel):
    pattern: PatternName
    background: str
    colour: str
    iterations: int

    @field_validator("background")
    @classmethod
    def check_background(cls, value: str) -> str:
        return validate_colour(value, "background")

    @field_validator("colour")
    @classmethod
    def check_colour(cls, value: str) -> str:
        return validate_colour(value, "colour")

    @model_validator(mode="after")
    def check_iterations(self) -> "GenerateRequest":
        validate_settings(self.pattern, self.iterations)
        return self


class GenerateResponse(BaseModel):
    svg: str


class RandomiseResponse(BaseModel):
    pattern: PatternName
    background: str
    colour: str
    iterations: int
    svg: str


@app.get("/", response_class=HTMLResponse)
def index() -> str:
    return INDEX_HTML


@app.post("/generate")
def api_generate(req: GenerateRequest) -> GenerateResponse:
    return GenerateResponse(
        svg=generate(req.pattern, req.background, req.colour, req.iterations)
    )


@app.get("/randomise")
def api_randomise() -> RandomiseResponse:
    s = random_settings()
    return RandomiseResponse(
        pattern=s["pattern"],
        background=s["background"],
        colour=s["colour"],
        iterations=s["iterations"],
        svg=generate(s["pattern"], s["background"], s["colour"], s["iterations"]),
    )


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8000, reload=False)

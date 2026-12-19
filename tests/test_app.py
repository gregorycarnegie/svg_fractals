import xml.etree.ElementTree as ET

import pytest
from fastapi.testclient import TestClient

from app import app
from fractals.fractal_funcs import ITERATION_RANGES

client = TestClient(app)


def test_index_returns_html_with_all_patterns():
    res = client.get("/")
    assert res.status_code == 200
    assert "text/html" in res.headers["content-type"]
    assert "/static/styles.css" in res.text
    assert "/static/app.js" in res.text
    for pattern in ITERATION_RANGES:
        assert f'value="{pattern}"' in res.text


def test_static_assets_are_served():
    css = client.get("/static/styles.css")
    assert css.status_code == 200
    assert "text/css" in css.headers["content-type"]

    js = client.get("/static/app.js")
    assert js.status_code == 200
    assert "javascript" in js.headers["content-type"]


@pytest.mark.parametrize("pattern", list(ITERATION_RANGES))
def test_generate_endpoint_succeeds_for_each_pattern(pattern):
    lo, _ = ITERATION_RANGES[pattern]
    res = client.post(
        "/generate",
        json={
            "pattern": pattern,
            "background": "#1a1a2e",
            "colour": "#5b8dee",
            "iterations": lo,
        },
    )
    assert res.status_code == 200
    svg = res.json()["svg"]
    root = ET.fromstring(svg)
    assert root.tag == "{http://www.w3.org/2000/svg}svg"


@pytest.mark.parametrize(
    "payload",
    [
        {
            "pattern": "unknown",
            "background": "#000000",
            "colour": "#ffffff",
            "iterations": 1,
        },
        {
            "pattern": "peano",
            "background": "#000000",
            "colour": "#ffffff",
            "iterations": 0,
        },
        {
            "pattern": "hilbert",
            "background": "#000000",
            "colour": "#ffffff",
            "iterations": -1,
        },
        {
            "pattern": "peano",
            "background": "#000000",
            "colour": "#ffffff",
            "iterations": 10,
        },
        {
            "pattern": "hilbert",
            "background": '" onclick="alert(1)',
            "colour": "#ffffff",
            "iterations": 1,
        },
        {
            "pattern": "hilbert",
            "background": "#000000",
            "colour": "not-a-colour!",
            "iterations": 1,
        },
    ],
)
def test_generate_endpoint_rejects_invalid_requests(payload):
    res = client.post("/generate", json=payload)
    assert res.status_code == 422


def test_randomise_endpoint_returns_valid_settings_and_svg():
    res = client.get("/randomise")
    assert res.status_code == 200
    data = res.json()
    assert data["pattern"] in ITERATION_RANGES
    lo, hi = ITERATION_RANGES[data["pattern"]]
    assert lo <= data["iterations"] <= hi
    assert data["background"].startswith("#")
    assert data["colour"].startswith("#")
    root = ET.fromstring(data["svg"])
    assert root.tag == "{http://www.w3.org/2000/svg}svg"

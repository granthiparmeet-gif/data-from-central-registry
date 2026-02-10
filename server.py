#!/usr/bin/env python3
"""FastAPI server wrapping the streaming analyzer and serving the frontend."""

from __future__ import annotations

import socket
from pathlib import Path
from typing import Iterable

import uvicorn
from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from analyze_keywords import (
    CATEGORIES,
    slugify,
    _dump_index,
    _load_detail_index,
    _process_parts,
)

BASE_DIR = Path(__file__).resolve().parent
DETAILS_DIR = BASE_DIR / "details"
CSV_DIR = BASE_DIR / "split_csv"
FRONTEND_DIR = BASE_DIR / "frontend"

app = FastAPI(title="Domain Keyword Analyzer")
app.mount("/static", StaticFiles(directory=FRONTEND_DIR), name="static")


class KeywordRow(BaseModel):
    keyword: str = Field(..., min_length=1)
    exclude: list[str] = Field(default_factory=list)


class KeywordResponse(BaseModel):
    keyword: str
    prefix_count: int
    suffix_count: int
    middle_count: int
    total_count: int


@app.get("/", response_class=HTMLResponse)
def index() -> HTMLResponse:
    return HTMLResponse(FRONTEND_DIR.joinpath("index.html").read_text(encoding="utf-8"))


@app.post("/analyze", response_model=list[KeywordResponse])
def analyze(rows: list[KeywordRow]) -> list[KeywordResponse]:
    if not rows:
        raise HTTPException(status_code=400, detail="Supply at least one keyword row")

    rules: list[dict] = []
    used_slugs: dict[str, int] = {}

    for row in rows:
        keyword = row.keyword.strip()
        if not keyword:
            continue
        excludes = [term.strip().lower() for term in row.exclude if term.strip()]
        base_slug = slugify(keyword)
        count = used_slugs.get(base_slug, 0)
        used_slugs[base_slug] = count + 1
        slug = base_slug if count == 0 else f"{base_slug}_{count}"
        rules.append(
            {
                "display": keyword,
                "keyword": keyword.lower(),
                "contains_not": excludes,
                "counts": {category: 0 for category in CATEGORIES},
                "slug": slug,
            }
        )

    if not rules:
        raise HTTPException(status_code=400, detail="No valid keywords provided")

    total_domains, file_count, index = _process_parts(CSV_DIR, rules, True, DETAILS_DIR)
    _dump_index(DETAILS_DIR, index)

    for rule in rules:
        rule["total"] = sum(rule["counts"].values())

    return [
        KeywordResponse(
            keyword=rule["display"],
            prefix_count=rule["counts"]["prefix"],
            suffix_count=rule["counts"]["suffix"],
            middle_count=rule["counts"]["middle"],
            total_count=rule["total"],
        )
        for rule in rules
    ]


@app.get("/details/{keyword}/{category}")
def details(keyword: str, category: str) -> StreamingResponse:
    normalized = category.lower()
    if normalized not in (*CATEGORIES, "total"):
        raise HTTPException(status_code=400, detail="category must be prefix, suffix, middle, or total")

    slug_map = _load_detail_index(DETAILS_DIR)
    slug = slug_map.get(keyword.lower(), slugify(keyword))

    files: list[Path] = []
    if normalized == "total":
        files = [DETAILS_DIR / f"{slug}_{cat}.txt" for cat in CATEGORIES]
    else:
        files = [DETAILS_DIR / f"{slug}_{normalized}.txt"]

    existing = [path for path in files if path.exists()]
    if not existing:
        raise HTTPException(status_code=404, detail="Detail file not yet available")

    return StreamingResponse(_file_stream(existing), media_type="text/plain")


def _file_stream(paths: Iterable[Path]) -> Iterable[str]:
    for path in paths:
        with path.open(encoding="utf-8") as fh:
            for line in fh:
                yield line


def _find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def main() -> None:
    if not FRONTEND_DIR.exists() or not FRONTEND_DIR.is_dir():
        raise RuntimeError(f"Frontend folder not found at {FRONTEND_DIR}")

    port = _find_free_port()
    print(f"Starting Domain Keyword Analyzer on http://127.0.0.1:{port}")
    uvicorn.run(app, host="127.0.0.1", port=port, log_level="info")


if __name__ == "__main__":
    main()

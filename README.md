Domain Keyword Analyzer
=======================

## Overview

This repo ships two ways to analyze the 50-part split CSV dataset without ever loading it in one go:

1. A **CLI helper** (`analyze_keywords.py`) that accepts a `Keyword,Contains Not` CSV, streams each part, applies exclusions, and optionally writes drill-down files.
2. A **FastAPI backend + vanilla web UI** that exposes the same streaming logic via `/analyze` and `/details` endpoints and delivers a polished, screenshot-inspired frontend.

Built-in safety guarantees:

- **Part-wise processing** – only one CSV file is read at a time.
- **Streaming counts** – exclusions are applied before any prefix/suffix/middle evaluation.
- **On-demand drill-downs** – detailed records are stored in `details/` and read only when requested; the UI fetches them only on click.

## CLI usage (optional)

1. Craft a `keywords.csv` with `Keyword` plus optional `Contains Not` (comma-separated).
2. Run `python3 analyze_keywords.py --save-details` to stream all 50 splits and persist drill-down files under `details/`.
3. If you want to revisit matches without rerunning the analyzer, use `python3 analyze_keywords.py --show-detail <keyword> <category>`.

This workflow mirrors the part-wise design described in the prompt.

## Running the web app + server

1. Install dependencies: `python3 -m pip install fastapi uvicorn`.
2. Start the FastAPI server with `python3 server.py`. It will:
   - Automatically pick an available port.
   - Print `Starting Domain Keyword Analyzer on http://0.0.0.0:<PORT>` so you know where to open the UI.
3. Open the printed URL in your browser. The UI:
   - Replaces the textarea with a 2-column, multi-row table (`Keyword` + `Contains Not`).
   - Lets you add/remove rows and specify comma-separated exclusions.
   - Sends structured rules to `POST /analyze` and reflects prefix/suffix/middle/total counts in a sortable table.
   - Supports drill-down panels that call `GET /details/{keyword}/{category}` only when you click a number.

All frontend assets live in `frontend/` and are served from `/static`. The server also streams records on-demand, so the UI stays responsive even with millions of domains.

## API reference

| Endpoint | Method | Description |
| --- | --- | --- |
| `/analyze` | POST | Accepts `[{ keyword: string, exclude: string[] }]`, streams the 50 split CSVs, writes `details/`, and returns counts per rule. |
| `/details/{keyword}/{category}` | GET | Streams `details/<slug>_{category}.txt` for `prefix`, `suffix`, `middle`, or aggregates all three when `category == total`. |

## Notes

- The backend uses the same streaming logic as `analyze_keywords.py`; the frontend simply reuses `POST /analyze` + `GET /details` to keep totals and drill-downs consistent.
- Because records are handled one CSV at a time, you can scale to millions of domains without hitting OOM.

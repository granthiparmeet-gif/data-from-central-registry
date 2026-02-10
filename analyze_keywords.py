#!/usr/bin/env python3
"""Stream the split_csv parts and tally domain counts for keyboard rules."""

from __future__ import annotations

import argparse
import csv
import json
import re
import shutil
from pathlib import Path
from typing import Iterable, Iterator


CATEGORIES = ("prefix", "suffix", "middle")


def slugify(value: str) -> str:
    clean = re.sub(r"[^0-9a-z]+", "_", value.strip().lower())
    return clean.strip("_") or "keyword"


def _csv_sort_key(path: Path) -> object:
    try:
        return int(path.stem)
    except ValueError:
        return path.name


def _parse_keyword_rows(coverage_path: Path) -> list[dict]:
    if not coverage_path.exists():
        raise FileNotFoundError(f"Keyword file not found: {coverage_path}")

    with coverage_path.open(newline="", encoding="utf-8") as fh:
        reader = csv.reader(fh)
        rows = [row for row in reader if any(cell.strip() for cell in row)]

    if not rows:
        raise ValueError("Keyword file is empty")

    start = 0
    first_row = [cell.strip().lower() for cell in rows[0]]
    if first_row and first_row[0] == "keyword":
        start = 1

    rules: list[dict] = []
    used_slugs: dict[str, int] = {}

    for row in rows[start:]:
        if not row:
            continue
        keyword = row[0].strip()
        if not keyword:
            continue
        contains = row[1] if len(row) > 1 else ""
        tokens = [tok for tok in (item.strip().lower() for item in contains.split(",")) if tok]
        base_slug = slugify(keyword)
        slug_count = used_slugs.get(base_slug, 0)
        used_slugs[base_slug] = slug_count + 1
        slug = base_slug if slug_count == 0 else f"{base_slug}_{slug_count}"
        rules.append(
            {
                "display": keyword,
                "keyword": keyword.lower(),
                "contains_not": tokens,
                "counts": {category: 0 for category in CATEGORIES},
                "slug": slug,
            }
        )

    if not rules:
        raise ValueError("No keywords parsed from keyword file")

    return rules


def _csv_paths(csv_dir: Path) -> list[Path]:
    candidates = sorted(csv_dir.glob("*.csv"), key=_csv_sort_key)
    if not candidates:
        raise FileNotFoundError(f"No CSV parts found inside {csv_dir}")
    return candidates


def _write_detail(handles: dict, handle_key: tuple[str, str], details_dir: Path, domain: str) -> None:
    if handle_key not in handles:
        path = details_dir / f"{handle_key[0]}_{handle_key[1]}.txt"
        handles[handle_key] = path.open("w", encoding="utf-8")
    handles[handle_key].write(domain + "\n")


def _process_parts(
    csv_dir: Path,
    rules: list[dict],
    save_details: bool,
    details_dir: Path,
) -> tuple[int, int, dict[tuple[str, str], str]]:
    csv_files = _csv_paths(csv_dir)
    total_domains = 0
    detail_handles: dict[tuple[str, str], object] = {}

    if save_details:
        if details_dir.exists():
            shutil.rmtree(details_dir)
        details_dir.mkdir(parents=True, exist_ok=True)

    for part in csv_files:
        with part.open(encoding="utf-8", errors="ignore") as fh:
            for raw in fh:
                domain = raw.strip()
                if not domain:
                    continue
                total_domains += 1
                domain_lower = domain.lower()
                for rule in rules:
                    if rule["contains_not"] and any(ex in domain_lower for ex in rule["contains_not"]):
                        continue
                    if domain_lower.startswith(rule["keyword"]):
                        rule["counts"]["prefix"] += 1
                        if save_details:
                            _write_detail(detail_handles, (rule["slug"], "prefix"), details_dir, domain)
                    if domain_lower.endswith(rule["keyword"]):
                        rule["counts"]["suffix"] += 1
                        if save_details:
                            _write_detail(detail_handles, (rule["slug"], "suffix"), details_dir, domain)
                    if rule["keyword"] in domain_lower:
                        rule["counts"]["middle"] += 1
                        if save_details:
                            _write_detail(detail_handles, (rule["slug"], "middle"), details_dir, domain)

    for fh in detail_handles.values():
        fh.close()

    index = {rule["display"].lower(): rule["slug"] for rule in rules}
    return total_domains, len(csv_files), index


def _dump_index(details_dir: Path, index: dict[str, str]) -> None:
    if not details_dir.exists():
        return
    payload = {"keywords": [{"display": disp, "slug": slug} for disp, slug in index.items()]}
    (details_dir / "index.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")


def _format_rules(rules: list[dict], sort_by: str, descending: bool) -> list[dict]:
    for rule in rules:
        rule["total"] = sum(rule["counts"].values())

    def sort_key(rule: dict) -> object:
        if sort_by == "keyword":
            return rule["display"].lower()
        if sort_by == "total":
            return rule["total"]
        return rule["counts"][sort_by]

    return sorted(rules, key=sort_key, reverse=descending)


def _print_table(rules: Iterable[dict]) -> None:
    name_col = "Keyword"
    header = f"{name_col:<20} | Prefix | Suffix | Middle | Total"
    print(header)
    print("-" * len(header))
    for rule in rules:
        counts = rule["counts"]
        row = (f"{rule['display']:<20} | {counts['prefix']:>6} | {counts['suffix']:>6} | "
               f"{counts['middle']:>6} | {rule['total']:>5}")
        print(row)


def _load_detail_index(details_dir: Path) -> dict[str, str]:
    index_path = details_dir / "index.json"
    if not index_path.exists():
        return {}
    payload = json.loads(index_path.read_text(encoding="utf-8"))
    return {entry["display"].lower(): entry["slug"] for entry in payload.get("keywords", [])}


def show_detail(args: argparse.Namespace) -> None:
    detail_args = args.show_detail
    if not detail_args or len(detail_args) != 2:
        raise SystemExit("--show-detail requires keyword and category (prefix, suffix, middle)")

    keyword, category = detail_args[0], detail_args[1].lower()
    if category not in CATEGORIES:
        raise SystemExit(f"Unknown category '{category}', choose one of {', '.join(CATEGORIES)}")

    details_dir = Path(args.details_dir)
    slug_map = _load_detail_index(details_dir)
    slug = slug_map.get(keyword.lower(), slugify(keyword))
    detail_file = details_dir / f"{slug}_{category}.txt"

    if not detail_file.exists():
        raise SystemExit(f"Detail file not found: {detail_file}")

    limit = args.detail_limit
    print(f"Detail list for keyword '{keyword}' ({category}), file: {detail_file}")
    with detail_file.open(encoding="utf-8") as fh:
        for index, line in enumerate(fh, 1):
            line = line.strip()
            if not line:
                continue
            print(f"{index:>6}: {line}")
            if limit and index >= limit:
                print(f"... showing first {limit} records (use --detail-limit 0 to show all)")
                break


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Stream-domain keyword analyzer that honors exclusion rules and produces drill-down files."
    )
    parser.add_argument(
        "--keywords",
        default="keywords.csv",
        type=Path,
        help="CSV with Keyword (required) and optional Contains Not",
    )
    parser.add_argument(
        "--csv-dir",
        default=Path("split_csv"),
        type=Path,
        help="Folder that contains the 50 CSV parts (streamed one file at a time)",
    )
    parser.add_argument(
        "--save-details",
        action="store_true",
        help="Persist matching records per keyword/category so drill-downs can be loaded without re-scanning",
    )
    parser.add_argument(
        "--details-dir",
        default=Path("details"),
        type=Path,
        help="Where to write/read the drill-down files",
    )
    parser.add_argument(
        "--sort-by",
        choices=("keyword", "prefix", "suffix", "middle", "total"),
        default="keyword",
        help="Sort the summary by one of the columns",
    )
    parser.add_argument(
        "--descending",
        action="store_true",
        help="Sort in descending order",
    )
    parser.add_argument(
        "--show-detail",
        nargs=2,
        metavar=("KEYWORD", "CATEGORY"),
        help="Show saved records for a single keyword/category (prefix, suffix, middle)",
    )
    parser.add_argument(
        "--detail-limit",
        type=int,
        default=100,
        help="When showing drill-down records, display at most this many lines (use 0 to show all)",
    )

    args = parser.parse_args()

    if args.show_detail:
        show_detail(args)
        return

    rules = _parse_keyword_rows(args.keywords)
    total_domains, total_files, index = _process_parts(
        args.csv_dir, rules, args.save_details, args.details_dir
    )
    if args.save_details:
        _dump_index(args.details_dir, index)

    ordered = _format_rules(rules, args.sort_by, args.descending)
    print(f"Processed {total_domains} domains across {total_files} CSV parts.")
    _print_table(ordered)


if __name__ == "__main__":
    main()

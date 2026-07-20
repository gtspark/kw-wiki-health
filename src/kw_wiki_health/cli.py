from __future__ import annotations

import argparse
from pathlib import Path

from .api import API_URL, BATCH_SIZE, MediaWikiClient
from .reports import write_reports


def _positive_int(value: str) -> int:
    number = int(value)
    if number < 1:
        raise argparse.ArgumentTypeError("must be at least 1")
    return number


def parser() -> argparse.ArgumentParser:
    command = argparse.ArgumentParser(
        prog="kw-wiki-health",
        description="Generate read-only maintenance reports for Cornish Wikipedia.",
    )
    command.add_argument("--output", type=Path, default=Path("reports"))
    command.add_argument("--stale-days", type=_positive_int, default=730)
    command.add_argument("--limit", type=_positive_int)
    command.add_argument("--api-url", default=API_URL)
    return command


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    client = MediaWikiClient(args.api_url)
    page_ids = client.list_page_ids(args.limit)
    print(f"Found {len(page_ids)} non-redirect namespace 0 pages.")

    records = []
    for start in range(0, len(page_ids), BATCH_SIZE):
        records.extend(client.fetch_page_batch(page_ids[start : start + BATCH_SIZE]))
        completed = min(start + BATCH_SIZE, len(page_ids))
        print(f"Fetched {completed}/{len(page_ids)} pages.", end="\r")
    if page_ids:
        print()

    counts = write_reports(records, args.output, stale_days=args.stale_days)
    for filename, count in counts.items():
        print(f"{args.output / filename}: {count} rows")
    return 0

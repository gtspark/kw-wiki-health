from __future__ import annotations

import argparse
from datetime import datetime, timezone
from pathlib import Path

from . import __version__
from .api import API_URL, BATCH_SIZE, MediaWikiClient
from .reports import write_metadata, write_reports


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

    generated_at = datetime.now(timezone.utc).replace(microsecond=0)
    counts = write_reports(
        records,
        args.output,
        stale_days=args.stale_days,
        now=generated_at,
    )
    metadata_path = write_metadata(
        args.output,
        generated_at=generated_at,
        api_url=args.api_url,
        stale_days=args.stale_days,
        page_count=len(records),
        tool_version=__version__,
    )
    for filename, count in counts.items():
        print(f"{args.output / filename}: {count} rows")
    print(metadata_path)
    return 0

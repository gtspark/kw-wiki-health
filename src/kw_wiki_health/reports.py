from __future__ import annotations

import csv
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Callable, Iterable

from .api import PageRecord


FIELDS = (
    "title",
    "url",
    "page_size_bytes",
    "last_edit",
    "wikidata_id",
    "external_link_count",
    "image_count",
    "category_count",
    "priority",
)


def _row(page: PageRecord) -> dict[str, str | int]:
    return {
        "title": page.title,
        "url": page.url,
        "page_size_bytes": page.page_size_bytes,
        "last_edit": page.last_edit,
        "wikidata_id": page.wikidata_id,
        "external_link_count": page.external_link_count,
        "image_count": page.image_count,
        "category_count": page.category_count,
        "priority": page.priority,
    }


def _write(path: Path, pages: Iterable[PageRecord]) -> int:
    rows = list(pages)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(_row(page) for page in rows)
    return len(rows)


def _last_edit(page: PageRecord) -> datetime:
    if not page.last_edit:
        return datetime.min.replace(tzinfo=timezone.utc)
    return datetime.fromisoformat(page.last_edit.replace("Z", "+00:00"))


def write_reports(
    pages: Iterable[PageRecord],
    output_dir: Path,
    *,
    stale_days: int = 730,
    now: datetime | None = None,
) -> dict[str, int]:
    records = list(pages)
    output_dir.mkdir(parents=True, exist_ok=True)
    current_time = now or datetime.now(timezone.utc)
    cutoff = current_time - timedelta(days=stale_days)

    reports: dict[
        str, tuple[Callable[[PageRecord], bool], Callable[[PageRecord], object]]
    ] = {
        "smallest-pages.csv": (
            lambda page: page.page_size_bytes < 1000,
            lambda page: (page.page_size_bytes, -page.priority, page.title.casefold()),
        ),
        "pages-without-sources.csv": (
            lambda page: page.external_link_count == 0,
            lambda page: (-page.priority, page.title.casefold()),
        ),
        "pages-without-wikidata.csv": (
            lambda page: not page.wikidata_id,
            lambda page: (-page.priority, page.title.casefold()),
        ),
        "pages-without-images.csv": (
            lambda page: page.image_count == 0,
            lambda page: (-page.priority, page.title.casefold()),
        ),
        "stale-pages.csv": (
            lambda page: _last_edit(page) < cutoff,
            lambda page: (_last_edit(page), -page.priority, page.title.casefold()),
        ),
    }

    counts = {}
    for filename, (include, sort_key) in reports.items():
        selected = sorted((page for page in records if include(page)), key=sort_key)
        counts[filename] = _write(output_dir / filename, selected)
    return counts


def write_metadata(
    output_dir: Path,
    *,
    generated_at: datetime,
    api_url: str,
    stale_days: int,
    page_count: int,
    tool_version: str,
) -> Path:
    metadata = {
        "generated_at": generated_at.astimezone(timezone.utc)
        .replace(microsecond=0)
        .isoformat()
        .replace("+00:00", "Z"),
        "api": api_url,
        "namespace": 0,
        "redirects_included": False,
        "stale_days": stale_days,
        "page_count": page_count,
        "tool_version": tool_version,
    }
    path = output_dir / "metadata.json"
    with path.open("w", encoding="utf-8") as handle:
        json.dump(metadata, handle, indent=2)
        handle.write("\n")
    return path

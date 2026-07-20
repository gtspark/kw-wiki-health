import csv
import json
from datetime import datetime, timezone

from kw_wiki_health.api import PageRecord
from kw_wiki_health.reports import FIELDS, write_metadata, write_reports


def page(
    title,
    *,
    size=1500,
    last_edit="2025-01-01T00:00:00Z",
    wikidata="Q1",
    links=1,
    images=1,
):
    return PageRecord(
        title=title,
        url=f"https://kw.wikipedia.org/wiki/{title}",
        page_size_bytes=size,
        last_edit=last_edit,
        wikidata_id=wikidata,
        external_link_count=links,
        image_count=images,
        category_count=2,
    )


def read_csv(path):
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def test_write_reports_filters_scores_and_sorts(tmp_path):
    pages = [
        page(
            "B",
            size=500,
            last_edit="2020-01-01T00:00:00Z",
            wikidata="",
            links=0,
            images=0,
        ),
        page("A", size=200, last_edit="2025-12-01T00:00:00Z"),
        page("C", images=0),
    ]

    counts = write_reports(
        pages,
        tmp_path,
        stale_days=730,
        now=datetime(2026, 7, 20, tzinfo=timezone.utc),
    )

    assert set(counts) == {
        "smallest-pages.csv",
        "pages-without-sources.csv",
        "pages-without-wikidata.csv",
        "pages-without-images.csv",
        "stale-pages.csv",
    }
    smallest = read_csv(tmp_path / "smallest-pages.csv")
    assert [row["title"] for row in smallest] == ["A", "B"]
    assert smallest[1]["priority"] == "8"
    assert read_csv(tmp_path / "pages-without-sources.csv")[0]["title"] == "B"
    assert read_csv(tmp_path / "pages-without-wikidata.csv")[0]["title"] == "B"
    assert [
        row["title"] for row in read_csv(tmp_path / "pages-without-images.csv")
    ] == [
        "B",
        "C",
    ]
    assert read_csv(tmp_path / "stale-pages.csv")[0]["title"] == "B"
    assert tuple(smallest[0]) == FIELDS


def test_write_metadata_records_snapshot_settings(tmp_path):
    generated_at = datetime(2026, 7, 20, 6, 29, 35, tzinfo=timezone.utc)

    path = write_metadata(
        tmp_path,
        generated_at=generated_at,
        api_url="https://kw.wikipedia.org/w/api.php",
        stale_days=730,
        page_count=7288,
        tool_version="0.1.0",
    )

    assert json.loads(path.read_text(encoding="utf-8")) == {
        "generated_at": "2026-07-20T06:29:35Z",
        "api": "https://kw.wikipedia.org/w/api.php",
        "namespace": 0,
        "redirects_included": False,
        "stale_days": 730,
        "page_count": 7288,
        "tool_version": "0.1.0",
    }

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any, Iterable

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry


API_URL = "https://kw.wikipedia.org/w/api.php"
USER_AGENT = "kw-wiki-health/0.1 (https://github.com/gtspark/kw-wiki-health)"
BATCH_SIZE = 50


class MediaWikiError(RuntimeError):
    pass


@dataclass(frozen=True)
class PageRecord:
    title: str
    url: str
    page_size_bytes: int
    last_edit: str
    wikidata_id: str
    external_link_count: int
    image_count: int
    category_count: int

    @property
    def priority(self) -> int:
        score = 0
        if self.page_size_bytes < 1000:
            score += 3
        if self.external_link_count == 0:
            score += 2
        if not self.wikidata_id:
            score += 2
        if self.image_count == 0:
            score += 1
        return score


@dataclass
class _Counts:
    external_links: set[str] = field(default_factory=set)
    images: set[str] = field(default_factory=set)
    categories: set[str] = field(default_factory=set)


def _session() -> requests.Session:
    retry = Retry(
        total=4,
        backoff_factor=0.5,
        status_forcelist=(429, 500, 502, 503, 504),
        allowed_methods=("GET",),
        respect_retry_after_header=True,
    )
    session = requests.Session()
    session.headers.update({"User-Agent": USER_AGENT})
    session.mount("https://", HTTPAdapter(max_retries=retry))
    return session


class MediaWikiClient:
    def __init__(
        self,
        endpoint: str = API_URL,
        *,
        session: requests.Session | None = None,
        timeout: float = 30,
    ) -> None:
        self.endpoint = endpoint
        self.session = session or _session()
        self.timeout = timeout

    def _query(self, params: dict[str, Any]) -> dict[str, Any]:
        request_params = {
            "action": "query",
            "format": "json",
            "formatversion": 2,
            "maxlag": 5,
            **params,
        }
        for attempt in range(4):
            response = self.session.get(
                self.endpoint,
                params=request_params,
                timeout=self.timeout,
            )
            response.raise_for_status()
            data = response.json()
            error = data.get("error")
            if not error:
                return data
            if error.get("code") == "maxlag" and attempt < 3:
                time.sleep(2**attempt)
                continue
            detail = error.get("info", "Unknown MediaWiki API error")
            raise MediaWikiError(detail)
        raise MediaWikiError("MediaWiki remained unavailable due to replication lag")

    def list_page_ids(self, limit: int | None = None) -> list[int]:
        page_ids: list[int] = []
        continuation: dict[str, Any] = {}

        while True:
            data = self._query(
                {
                    "list": "allpages",
                    "apnamespace": 0,
                    "apfilterredir": "nonredirects",
                    "aplimit": "max",
                    **continuation,
                }
            )
            for page in data["query"]["allpages"]:
                page_ids.append(page["pageid"])
                if limit is not None and len(page_ids) >= limit:
                    return page_ids

            continuation = data.get("continue", {})
            if not continuation:
                return page_ids

    def fetch_page_batch(self, page_ids: Iterable[int]) -> list[PageRecord]:
        ids = list(page_ids)
        if not ids:
            return []
        if len(ids) > BATCH_SIZE:
            raise ValueError(f"A page batch cannot exceed {BATCH_SIZE} pages")

        joined_ids = "|".join(str(page_id) for page_id in ids)
        metadata = self._query(
            {
                "pageids": joined_ids,
                "prop": "info|revisions|pageprops",
                "inprop": "url",
                "rvprop": "timestamp",
            }
        )
        pages = {
            page["pageid"]: page
            for page in metadata["query"]["pages"]
            if not page.get("missing") and page.get("ns") == 0
        }
        counts = {page_id: _Counts() for page_id in pages}

        continuation: dict[str, Any] = {}
        while True:
            data = self._query(
                {
                    "pageids": joined_ids,
                    "prop": "extlinks|images|categories",
                    "ellimit": "max",
                    "imlimit": "max",
                    "cllimit": "max",
                    **continuation,
                }
            )
            for page in data["query"]["pages"]:
                page_counts = counts.get(page.get("pageid"))
                if page_counts is None:
                    continue
                page_counts.external_links.update(
                    link["url"] for link in page.get("extlinks", [])
                )
                page_counts.images.update(
                    image["title"] for image in page.get("images", [])
                )
                page_counts.categories.update(
                    category["title"] for category in page.get("categories", [])
                )

            continuation = data.get("continue", {})
            if not continuation:
                break

        records = []
        for page_id, page in pages.items():
            page_counts = counts[page_id]
            revisions = page.get("revisions", [])
            records.append(
                PageRecord(
                    title=page["title"],
                    url=page.get("canonicalurl", page.get("fullurl", "")),
                    page_size_bytes=page.get("length", 0),
                    last_edit=revisions[0]["timestamp"] if revisions else "",
                    wikidata_id=page.get("pageprops", {}).get("wikibase_item", ""),
                    external_link_count=len(page_counts.external_links),
                    image_count=len(page_counts.images),
                    category_count=len(page_counts.categories),
                )
            )
        return records

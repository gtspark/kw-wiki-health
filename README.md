# kw-wiki-health

`kw-wiki-health` produces read-only maintenance reports for the Cornish
Wikipedia from its public MediaWiki API.

> **This tool makes no edits and does not determine editorial priorities. It exposes maintenance information for Cornish Wikipedia editors.**

The crawler reads non-redirect pages in namespace 0 and writes five CSV files.
There is no frontend, database, login, or write path.

## Run it

Python 3.10 or newer is required.

```bash
python -m pip install -e .
kw-wiki-health --output reports
```

For a short test run:

```bash
kw-wiki-health --limit 25 --output reports
```

The stale threshold defaults to 730 days and can be changed with
`--stale-days`.

## Output

Each report contains:

```text
title
url
page_size_bytes
last_edit
wikidata_id
external_link_count
image_count
category_count
priority
```

The command creates:

- `smallest-pages.csv`: pages smaller than 1,000 bytes
- `pages-without-sources.csv`: pages with no external links
- `pages-without-wikidata.csv`: pages without a Wikidata item
- `pages-without-images.csv`: pages with no images
- `stale-pages.csv`: pages older than the stale threshold
- `metadata.json`: snapshot time, API, crawl settings, page count, and tool version

`pages-without-sources.csv` uses external links as a deliberately simple
signal. A page with no external links is not necessarily unsourced, and a page
with external links is not necessarily well sourced.

The priority score is intentionally primitive:

```text
+3  page is smaller than 1,000 bytes
+2  page has no external links
+2  page has no Wikidata item
+1  page has no images
```

The score orders maintenance information; it is not an assessment of article
importance or quality.

## Data source

The crawler sends GET requests to:

```text
https://kw.wikipedia.org/w/api.php
```

It uses `allpages`, `info`, `revisions`, `pageprops`, `extlinks`, `images`, and
`categories`. Redirects are excluded because they would otherwise dominate
several lists. Counts reflect the data returned by MediaWiki, including items
introduced through transclusion where MediaWiki reports them.

Requests use a project-specific user agent, retries, API continuation, and
`maxlag=5`. No authentication or edit token is used.

## Development

```bash
python -m pip install -e '.[dev]'
pytest
```

Toolforge or scheduled publishing can be considered later if Cornish
Wikipedia editors find the reports useful. Neither is part of this prototype.

## License

MIT

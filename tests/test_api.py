from kw_wiki_health.api import MediaWikiClient


class StubClient(MediaWikiClient):
    def __init__(self, responses):
        self.responses = iter(responses)

    def _query(self, params):
        return next(self.responses)


def test_list_page_ids_follows_continuation_and_limit():
    client = StubClient(
        [
            {
                "continue": {"apcontinue": "C", "continue": "-||"},
                "query": {"allpages": [{"pageid": 1}, {"pageid": 2}]},
            },
            {"batchcomplete": True, "query": {"allpages": [{"pageid": 3}]}},
        ]
    )

    assert client.list_page_ids(limit=3) == [1, 2, 3]


def test_fetch_page_batch_merges_property_continuation():
    client = StubClient(
        [
            {
                "batchcomplete": True,
                "query": {
                    "pages": [
                        {
                            "pageid": 1,
                            "ns": 0,
                            "title": "An folen",
                            "canonicalurl": "https://kw.wikipedia.org/wiki/An_folen",
                            "length": 900,
                            "revisions": [{"timestamp": "2020-01-02T03:04:05Z"}],
                            "pageprops": {"wikibase_item": "Q1"},
                        }
                    ]
                },
            },
            {
                "continue": {"elcontinue": "1|x", "continue": "||"},
                "query": {
                    "pages": [
                        {
                            "pageid": 1,
                            "extlinks": [{"url": "https://example.com/a"}],
                            "images": [{"title": "Restren:A.jpg"}],
                        }
                    ]
                },
            },
            {
                "batchcomplete": True,
                "query": {
                    "pages": [
                        {
                            "pageid": 1,
                            "extlinks": [
                                {"url": "https://example.com/a"},
                                {"url": "https://example.com/b"},
                            ],
                            "categories": [{"title": "Klass:A"}],
                        }
                    ]
                },
            },
        ]
    )

    [page] = client.fetch_page_batch([1])

    assert page.title == "An folen"
    assert page.last_edit == "2020-01-02T03:04:05Z"
    assert page.wikidata_id == "Q1"
    assert page.external_link_count == 2
    assert page.image_count == 1
    assert page.category_count == 1
    assert page.priority == 3

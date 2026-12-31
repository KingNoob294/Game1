import unittest
from nick.research import (
    GeminiGoogleSearchProvider, ResearchEngine, ResearchError,
    ResearchResult, ResearchSource,
)


class StubProvider:
    name = "stub"

    def __init__(self, result):
        self.result = result
        self.queries = []

    def search(self, query):
        self.queries.append(query)
        return self.result


class ResearchEngineTests(unittest.TestCase):
    def test_rejects_empty_and_oversized_queries(self):
        engine = ResearchEngine(())
        for query in ("", " "):
            with self.assertRaises(ValueError):
                engine.search(query)
        with self.assertRaises(ValueError):
            engine.search("x" * 513)

    def test_deduplicates_and_rejects_unsafe_urls(self):
        result = ResearchResult("q", "answer", (
            ResearchSource("safe", "https://example.com/a", "snippet", "stub"),
            ResearchSource("duplicate", "https://example.com/a", "snippet", "stub"),
            ResearchSource("javascript", "javascript:alert(1)", "", "stub"),
            ResearchSource("credential", "https://user:pass@example.com/", "", "stub"),
        ))
        engine = ResearchEngine((StubProvider(result),), max_sources=5)
        found = engine.search(" q ")
        self.assertEqual(len(found[0].sources), 1)
        self.assertEqual(found[0].sources[0].uri, "https://example.com/a")

    def test_source_limit_is_enforced(self):
        sources = tuple(
            ResearchSource(str(i), f"https://example.com/{i}", "", "stub")
            for i in range(4)
        )
        engine = ResearchEngine((StubProvider(ResearchResult("q", "a", sources)),), max_sources=2)
        self.assertEqual(len(engine.search("q")[0].sources), 2)

    def test_gemini_adapter_sends_search_tool_and_extracts_citations(self):
        captured = {}

        def transport(url, payload):
            captured["url"] = url
            captured["payload"] = payload
            return {"candidates": [{
                "content": {"parts": [{"text": "Grounded answer"}]},
                "groundingMetadata": {
                    "webSearchQueries": ["test query"],
                    "groundingChunks": [{"web": {
                        "title": "Example", "uri": "https://example.com/"
                    }}],
                    "searchEntryPoint": {"renderedContent": "<div>Search</div>"},
                },
            }]}

        provider = GeminiGoogleSearchProvider("test-key", "gemini-2.5-flash", transport)
        result = provider.search("test query")
        self.assertEqual(result.answer, "Grounded answer")
        self.assertEqual(result.sources[0].uri, "https://example.com/")
        self.assertEqual(result.search_queries, ("test query",))
        self.assertIn("google_search", captured["payload"]["tools"][0])
        self.assertNotIn("test-key", captured["url"])

    def test_missing_grounding_metadata_is_not_fabricated(self):
        provider = GeminiGoogleSearchProvider(
            "test-key", "gemini-2.5-flash",
            lambda url, payload: {"candidates": [{
                "content": {"parts": [{"text": "Ungrounded"}]}
            }]},
        )
        result = provider.search("topic")
        self.assertEqual(result.sources, ())
        self.assertEqual(result.search_queries, ())


if __name__ == "__main__":
    unittest.main()

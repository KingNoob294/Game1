import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from nick.agents import get_agent_profile
from nick.agent_runtime import AgentRuntimeStore, AgentExecutionContext, CapabilityDenied
from nick.model_tools import execute_model_tool, tool_declarations_for_profile
from nick.research import ResearchResult, ResearchSource
from nick.research_tools import register_research_tools
from nick.tool_broker import ToolBroker


class StubWebProvider:
    name = "stub_web"

    def search(self, query):
        return ResearchResult(
            query, "grounded test answer",
            (ResearchSource("Primary docs", "https://example.org/docs", "fixture", "stub_web"),),
            ("fixture query",), language="en",
        )


class StubGitHubProvider:
    def search(self, query):
        return ResearchResult(
            query, "metadata only",
            (ResearchSource("org/repo:file.py", "https://github.com/org/repo/blob/main/file.py",
                            "contents not fetched", "github_code_search"),),
            language="code",
        )


class StubDocsReader:
    def __init__(self):
        self.repositories_seen = None

    def read_allowlisted_documents(self, repositories, max_files, max_chars, max_total_chars):
        self.repositories_seen = tuple(repositories)
        from nick.connectors.github import SourceDocument
        return [SourceDocument("org/repo", "docs/guide.md", "https://github.com/org/repo/blob/main/docs/guide.md",
                               "The simulation kernel uses deterministic ticks.")]


class ResearchToolIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = AgentRuntimeStore(Path(self.tmp.name) / "agents.sqlite3")
        self.config = SimpleNamespace(
            research_languages=("en", "zh-CN", "ru", "fa"),
            gemini_api_key="test-key", gemini_model="test-model",
            github_token="test-token", repositories=("org/repo",),
            max_files_per_repository=12, max_file_chars=12000,
            max_total_chars=120000,
        )
        self.broker = ToolBroker()
        self.docs = StubDocsReader()
        self.registered = register_research_tools(
            self.config, self.broker,
            web_providers=(StubWebProvider(),),
            github_provider=StubGitHubProvider(),
            docs_reader=self.docs,
        )

    def tearDown(self):
        self.tmp.cleanup()

    def test_registers_only_three_host_research_handlers(self):
        self.assertEqual(self.registered, ("search.web", "search.github", "search.docs"))
        self.assertEqual(set(self.broker._handlers), set(self.registered))

    def test_research_role_can_call_all_declared_search_tools(self):
        profile = get_agent_profile("RESEARCH")
        context = AgentExecutionContext(profile, self.store, self.broker)
        declarations = {item["name"] for item in tool_declarations_for_profile(profile)}
        self.assertTrue({"search_web", "search_github", "search_docs"} <= declarations)

        web = execute_model_tool(context, "search_web", {"query": "simulation kernel"})
        github = execute_model_tool(context, "search_github", {"query": "simulation kernel"})
        docs = execute_model_tool(context, "search_docs", {"query": "simulation kernel"})
        self.assertEqual(web[0]["answer"], "grounded test answer")
        self.assertEqual(web[0]["sources"][0]["uri"], "https://example.org/docs")
        self.assertEqual(github[0]["language"], "code")
        self.assertEqual(docs[0]["repository"], "org/repo")
        self.assertEqual(self.docs.repositories_seen, ("org/repo",))

    def test_search_argument_validation_rejects_extra_fields_and_long_queries(self):
        context = AgentExecutionContext(get_agent_profile("RESEARCH"), self.store, self.broker)
        with self.assertRaises(ValueError):
            execute_model_tool(context, "search_web", {"query": "x", "url": "https://evil.invalid"})
        with self.assertRaises(ValueError):
            execute_model_tool(context, "search_docs", {"query": "x" * 257})

    def test_host_allowlist_is_used_for_document_search(self):
        context = AgentExecutionContext(get_agent_profile("ARCHITECT"), self.store, self.broker)
        execute_model_tool(context, "search_docs", {"query": "architecture"})
        self.assertEqual(self.docs.repositories_seen, ("org/repo",))

    def test_persistent_audit_records_research_tool_without_payloads(self):
        from nick.agent_runtime import PersistentAuditBroker
        audited = PersistentAuditBroker(self.broker, self.store)
        context = AgentExecutionContext(get_agent_profile("RESEARCH"), self.store, audited)
        execute_model_tool(context, "search_web", {"query": "private search phrase"})
        events = self.store.tool_audit_events("RESEARCH")
        self.assertEqual(events[0]["capability"], "search.web")
        self.assertEqual(events[0]["status"], "completed")
        self.assertNotIn("private search phrase", str(events))


if __name__ == "__main__":
    unittest.main()

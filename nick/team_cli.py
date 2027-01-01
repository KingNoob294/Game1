"""Command-line entry point for the eight-agent NICK team."""
import argparse
import sys
from pathlib import Path

from .agent_runtime import AgentRuntimeStore, PersistentAuditBroker
from .agent_scopes import AgentScopedToolBroker
from .config import Config
from .connectors.github import GitHubError, GitHubReader
from .local_tools import create_local_tool_broker
from .orchestrator import _source_context
from .providers.gemini import GeminiProvider, ProviderError
from .process_tool_bridge import ParentToolProcessRunner
from .research import (
    GeminiGoogleSearchProvider, GitHubCodeSearchProvider,
    ResearchEngine, ResearchError,
)
from .research_tools import register_research_tools
from .team_engine import TeamEngine


def _research_context(results):
    blocks = []
    for result in results:
        blocks.append(
            f"\n--- RESEARCH QUERY [{result.language or 'unspecified'}]: {result.query} ---\n"
            f"Grounded answer:\n{result.answer}\n"
            "Sources (grounding or repository metadata only):\n"
            + ("\n".join(f"- {s.title}: {s.uri}\n  {s.snippet}" for s in result.sources)
               or "- No grounded sources were returned; do not treat this answer as verified.")
            + "\nSearch queries:\n"
            + ("\n".join(f"- {q}" for q in result.search_queries)
               or "- No search query metadata was returned.")
        )
        if result.suggestions_html:
            language = result.language or "unknown"
            safe_language = "".join(ch for ch in language if ch.isalnum() or ch == "-")
            target = Path(f".nick/google-search-suggestions-{safe_language}.html")
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(result.suggestions_html, encoding="utf-8")
            print(f"Google Search suggestions saved to: {target}", file=sys.stderr)
    return "\n".join(blocks)


def main():
    parser = argparse.ArgumentParser(prog="nick-team")
    parser.add_argument("task", nargs="+", help="task for the eight specialist agents")
    args = parser.parse_args()
    cfg = Config.from_env()
    if not cfg.gemini_api_key:
        print("NICK run failed: GEMINI_API_KEY is not configured.", file=sys.stderr)
        raise SystemExit(2)
    try:
        task = " ".join(args.task)
        root = Path.cwd().resolve()
        reader = GitHubReader(cfg.github_token)
        documents = reader.read_allowlisted_documents(
            cfg.repositories, cfg.max_files_per_repository,
            cfg.max_file_chars, cfg.max_total_chars
        ) if cfg.repositories else []
        providers = [
            GeminiGoogleSearchProvider(
                cfg.gemini_api_key, cfg.gemini_model, language=language
            )
            for language in cfg.research_languages
        ]
        if cfg.github_token and cfg.repositories:
            providers.append(GitHubCodeSearchProvider(
                cfg.github_token, cfg.repositories
            ))
        search = ResearchEngine(tuple(providers), max_sources=60)
        research_evidence = _research_context(search.search(task))
        repository_evidence = _source_context(documents)
        evidence = "\n\n".join(
            part for part in (research_evidence, repository_evidence) if part
        )
        base_broker = create_local_tool_broker(root)
        registered_research = register_research_tools(cfg, base_broker)
        print("Registered host research tools:", ", ".join(registered_research), file=sys.stderr)
        store = AgentRuntimeStore(root / ".nick/agents.sqlite3")
        broker = PersistentAuditBroker(AgentScopedToolBroker(base_broker), store)
        engine = TeamEngine(
            store,
            lambda agent_id: GeminiProvider(
                cfg.gemini_api_key, cfg.gemini_model,
                request_timeout_seconds=cfg.model_request_timeout_seconds,
                generation_timeout_seconds=cfg.model_generation_timeout_seconds,
            ),
            tool_broker=broker,
            process_runner=ParentToolProcessRunner(),
        )
        result = engine.run(task, evidence=evidence)
    except (ProviderError, GitHubError, ResearchError, OSError, ValueError) as exc:
        print(f"NICK team run failed: {exc}", file=sys.stderr)
        raise SystemExit(2) from None
    for item in result.results:
        print("\n" + "=" * 18 + " NICK " + item.agent_id + " " + "=" * 18)
        print(item.output)


if __name__ == "__main__":
    main()

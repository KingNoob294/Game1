"""Command-line entry point for the eight-agent NICK team."""
import argparse
import sys

from .agent_runtime import AgentRuntimeStore
from .config import Config
from .connectors.github import GitHubError, GitHubReader
from .orchestrator import _source_context
from .providers.gemini import GeminiProvider, ProviderError
from .team_engine import TeamEngine


def main():
    parser = argparse.ArgumentParser(prog="nick-team")
    parser.add_argument("task", nargs="+", help="task for the eight specialist agents")
    args = parser.parse_args()
    cfg = Config.from_env()
    if not cfg.gemini_api_key:
        print("NICK run failed: GEMINI_API_KEY is not configured.", file=sys.stderr)
        raise SystemExit(2)
    try:
        reader = GitHubReader(cfg.github_token)
        documents = reader.read_allowlisted_documents(
            cfg.repositories, cfg.max_files_per_repository,
            cfg.max_file_chars, cfg.max_total_chars
        ) if cfg.repositories else []
        engine = TeamEngine(
            AgentRuntimeStore(".nick/agents.sqlite3"),
            lambda agent_id: GeminiProvider(cfg.gemini_api_key, cfg.gemini_model),
        )
        result = engine.run(" ".join(args.task), evidence=_source_context(documents))
    except (ProviderError, GitHubError, OSError, ValueError) as exc:
        print(f"NICK team run failed: {exc}", file=sys.stderr)
        raise SystemExit(2) from None
    for item in result.results:
        print("\n" + "=" * 18 + " NICK " + item.agent_id + " " + "=" * 18)
        print(item.output)


if __name__ == "__main__":
    main()

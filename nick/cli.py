"""Command-line entry point."""
from __future__ import annotations

import argparse
import sys
from .config import Config
from .connectors.github import GitHubReader, GitHubError
from .providers.gemini import GeminiProvider, ProviderError
from .orchestrator import Orchestrator


def main() -> None:
    parser = argparse.ArgumentParser(prog="nick", description="NICK multi-agent development runtime")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("doctor", help="check local runtime configuration")
    sub.add_parser("repos", help="list repositories visible to the GitHub token")
    run_parser = sub.add_parser("run", help="run the multi-agent role pipeline")
    run_parser.add_argument("task", nargs="+", help="task for NICK")
    args = parser.parse_args()
    cfg = Config.from_env()

    if args.command == "doctor":
        print("Python runtime: OK")
        print("Gemini API key:", "configured" if cfg.gemini_api_key else "missing")
        print("GitHub token:", "configured" if cfg.github_token else "missing (public sources only)")
        print("Allowlisted repositories:", len(cfg.repositories))
        print("Model:", cfg.gemini_model)
        print("Source character budget:", cfg.max_total_chars)
        print("Secrets are never printed.")
        if not cfg.gemini_api_key:
            sys.exit(2)
        return

    if args.command == "repos":
        try:
            repos = GitHubReader(cfg.github_token).list_repositories(cfg.max_repositories)
        except GitHubError as exc:
            print(f"GitHub discovery failed: {exc}", file=sys.stderr)
            sys.exit(2)
        for repo in repos:
            visibility = "private" if repo["private"] else "public"
            print(f'{repo["full_name"]} [{visibility}] — {repo["default_branch"]}')
        print(f"\nDiscovered {len(repos)} repositories. Add selected owner/repo values to NICK_REPOSITORIES.")
        return

    if args.command == "run":
        try:
            provider = GeminiProvider(cfg.gemini_api_key, cfg.gemini_model)
            engine = Orchestrator(
                provider, GitHubReader(cfg.github_token), cfg.repositories,
                cfg.max_files_per_repository, cfg.max_file_chars, cfg.max_total_chars
            )
            results = engine.run(" ".join(args.task))
        except (ProviderError, GitHubError) as exc:
            print(f"NICK run failed: {exc}", file=sys.stderr)
            sys.exit(2)
        for role, output in results:
            print(f"\n{'=' * 18} NICK {role} {'=' * 18}\n")
            print(output)


if __name__ == "__main__":
    main()

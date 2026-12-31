"""NICK command line interface."""
import argparse
import sys
from .config import Config
from .connectors.github import GitHubReader, GitHubError
from .providers.gemini import GeminiProvider, ProviderError
from .orchestrator import Orchestrator
from .storage import ProjectStore
from .workspace import apply_proposal, WorkspaceError
from .execution import run_checks, ExecutionError

def main():
    parser = argparse.ArgumentParser(prog="nick")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("doctor"); sub.add_parser("repos"); sub.add_parser("history"); sub.add_parser("memory")
    tests = sub.add_parser("verify", help="run bounded allowlisted checks in an existing workspace")
    tests.add_argument("--workspace", default=".")
    tests.add_argument("--timeout", type=int, default=60)
    tests.add_argument("--no-godot", action="store_true")
    remember = sub.add_parser("remember"); remember.add_argument("key"); remember.add_argument("value")
    decision = sub.add_parser("decision"); decision.add_argument("key"); decision.add_argument("status", choices=["CONFIRMED","OPEN","PROPOSAL","REJECTED"]); decision.add_argument("detail")
    apply = sub.add_parser("apply-proposal"); apply.add_argument("proposal"); apply.add_argument("--workspace", default="."); apply.add_argument("--approve", action="store_true")
    run = sub.add_parser("run"); run.add_argument("task", nargs="+")
    args = parser.parse_args()
    cfg = Config.from_env()
    store = ProjectStore()
    if args.command == "doctor":
        print("Python runtime: OK")
        print("Gemini API key:", "configured" if cfg.gemini_api_key else "missing")
        print("GitHub token:", "configured" if cfg.github_token else "missing")
        print("Allowlisted repositories:", len(cfg.repositories))
        print("Model:", cfg.gemini_model)
        print("Persistent database:", store.path)
        print("Secrets are never printed.")
        if not cfg.gemini_api_key: sys.exit(2)
        return
    if args.command == "repos":
        try: repos = GitHubReader(cfg.github_token).list_repositories(cfg.max_repositories)
        except GitHubError as exc: print(exc, file=sys.stderr); sys.exit(2)
        for repo in repos: print(f'{repo["full_name"]} [{"private" if repo["private"] else "public"}] — {repo["default_branch"]}')
        return
    if args.command == "history":
        for item in store.recent_tasks(): print(f'#{item["id"]} [{item["status"]}] {item["created_at"]} — {item["task"]}')
        return
    if args.command == "memory":
        print("PROJECT MEMORY")
        for key, value in store.memories(): print(f"- {key}: {value}")
        print("DECISION LEDGER")
        for key, status, detail in store.decisions(): print(f"- {key} [{status}]: {detail}")
        print("RECENT TEST RUNS")
        for name, status, code, duration, created in store.recent_test_runs():
            print(f"- {name} [{status}] exit={code} duration={duration}s at {created}")
        return
    if args.command == "verify":
        try:
            results = run_checks(args.workspace, args.timeout, store, not args.no_godot)
        except (ExecutionError, OSError) as exc:
            print(f"Verification could not start: {exc}", file=sys.stderr)
            sys.exit(2)
        failed = False
        for result in results:
            print(f"[{result.status}] {result.name} ({result.duration_seconds}s)")
            if result.stderr: print(result.stderr)
            if result.stdout: print(result.stdout)
            failed = failed or result.status in {"FAIL", "TIMEOUT"}
        if failed: sys.exit(1)
        return
    if args.command == "remember":
        store.remember(args.key, args.value); print("Memory saved."); return
    if args.command == "decision":
        store.record_decision(args.key, args.status, args.detail); print("Decision saved."); return
    if args.command == "apply-proposal":
        try: written = apply_proposal(args.proposal, args.workspace, args.approve)
        except (WorkspaceError, OSError, ValueError) as exc:
            print(f"Proposal not applied: {exc}", file=sys.stderr); sys.exit(2)
        print("Applied approved files:", *written, sep="\n- "); return
    if args.command == "run":
        try:
            engine = Orchestrator(GeminiProvider(cfg.gemini_api_key,cfg.gemini_model), GitHubReader(cfg.github_token),
                                  cfg.repositories,cfg.max_files_per_repository,cfg.max_file_chars,cfg.max_total_chars,store)
            results = engine.run(" ".join(args.task))
        except (ProviderError,GitHubError) as exc:
            print(f"NICK run failed: {exc}", file=sys.stderr); sys.exit(2)
        for role, output in results: print(f"\n{'='*18} NICK {role} {'='*18}\n{output}")

if __name__ == "__main__":
    main()

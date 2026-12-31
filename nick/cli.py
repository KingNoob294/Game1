"""NICK command line interface."""
import argparse, sys
from .config import Config
from .connectors.github import GitHubReader, GitHubError
from .providers.gemini import GeminiProvider, ProviderError
from .orchestrator import Orchestrator
from .storage import ProjectStore
from .workspace import apply_proposal, WorkspaceError

def main():
    parser=argparse.ArgumentParser(prog="nick")
    sub=parser.add_subparsers(dest="command",required=True)
    sub.add_parser("doctor"); sub.add_parser("repos"); sub.add_parser("history"); sub.add_parser("memory")
    remember=sub.add_parser("remember"); remember.add_argument("key"); remember.add_argument("value")
    decision=sub.add_parser("decision"); decision.add_argument("key"); decision.add_argument("status",choices=["CONFIRMED","OPEN","PROPOSAL","REJECTED"]); decision.add_argument("detail")
    apply=sub.add_parser("apply-proposal"); apply.add_argument("proposal"); apply.add_argument("--workspace",default="."); apply.add_argument("--approve",action="store_true")
    run=sub.add_parser("run"); run.add_argument("task",nargs="+")
    args=parser.parse_args(); cfg=Config.from_env(); store=ProjectStore()
    if args.command=="doctor":
        print("Python runtime: OK"); print("Gemini API key:", "configured" if cfg.gemini_api_key else "missing")
        print("GitHub token:", "configured" if cfg.github_token else "missing")
        print("Allowlisted repositories:",len(cfg.repositories)); print("Model:",cfg.gemini_model)
        print("Persistent database:",store.path); print("Secrets are never printed.")
        if not cfg.gemini_api_key: sys.exit(2)
        return
    if args.command=="repos":
        try: repos=GitHubReader(cfg.github_token).list_repositories(cfg.max_repositories)
        except GitHubError as exc: print(exc,file=sys.stderr); sys.exit(2)
        for r in repos: print(f'{r["full_name"]} [{"private" if r["private"] else "public"}] — {r["default_branch"]}')
        return
    if args.command=="history":
        for x in store.recent_tasks(): print(f'#{x["id"]} [{x["status"]}] {x["created_at"]} — {x["task"]}')
        return
    if args.command=="memory":
        print("PROJECT MEMORY")
        for k,v in store.memories(): print(f"- {k}: {v}")
        print("DECISION LEDGER")
        for k,s,d in store.decisions(): print(f"- {k} [{s}]: {d}")
        return
    if args.command=="remember": store.remember(args.key,args.value); print("Memory saved."); return
    if args.command=="decision": store.record_decision(args.key,args.status,args.detail); print("Decision saved."); return
    if args.command=="apply-proposal":
        try: written=apply_proposal(args.proposal,args.workspace,args.approve)
        except (WorkspaceError,OSError,ValueError) as exc: print(f"Proposal not applied: {exc}",file=sys.stderr); sys.exit(2)
        print("Applied approved files:",*written,sep="\n- "); return
    if args.command=="run":
        try:
            engine=Orchestrator(GeminiProvider(cfg.gemini_api_key,cfg.gemini_model),GitHubReader(cfg.github_token),cfg.repositories,cfg.max_files_per_repository,cfg.max_file_chars,cfg.max_total_chars,store)
            results=engine.run(" ".join(args.task))
        except (ProviderError,GitHubError) as exc: print(f"NICK run failed: {exc}",file=sys.stderr); sys.exit(2)
        for role,out in results: print(f"\n{'='*18} NICK {role} {'='*18}\n{out}")

if __name__=="__main__": main()

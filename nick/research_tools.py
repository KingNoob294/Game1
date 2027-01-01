"""Host-owned, role-gated research handlers for the NICK team runtime."""
from __future__ import annotations

from dataclasses import asdict, is_dataclass

from .research import (
    GeminiGoogleSearchProvider, GitHubCodeSearchProvider, ResearchEngine,
)


def _result_payload(results):
    payload = []
    for result in results:
        payload.append({
            "query": result.query,
            "language": result.language,
            "answer": result.answer,
            "search_queries": list(result.search_queries),
            "sources": [asdict(source) for source in result.sources],
        })
    return payload


def register_research_tools(config, broker, *, web_providers=None,
                            github_provider=None, docs_reader=None):
    """Register only bounded search handlers; repository scope is host config."""
    register = getattr(broker, "register", None)
    if not callable(register):
        raise TypeError("broker must expose host-only register().")

    languages = tuple(config.research_languages)
    if web_providers is None:
        web_providers = tuple(
            GeminiGoogleSearchProvider(
                config.gemini_api_key, config.gemini_model, language=language
            )
            for language in languages
        ) if config.gemini_api_key else ()
    web_engine = ResearchEngine(tuple(web_providers), max_sources=40)

    if github_provider is None and config.github_token and config.repositories:
        github_provider = GitHubCodeSearchProvider(
            config.github_token, config.repositories, max_results_per_repository=5
        )
    if docs_reader is None:
        from .connectors.github import GitHubReader
        docs_reader = GitHubReader(config.github_token)

    def search_web(query: str):
        return _result_payload(web_engine.search(query))

    def search_github(query: str):
        if github_provider is None:
            raise RuntimeError("GitHub code search is not configured.")
        return _result_payload(ResearchEngine((github_provider,), max_sources=40).search(query))

    def search_docs(query: str):
        if not isinstance(query, str) or not query.strip() or len(query) > 256:
            raise ValueError("query must contain 1-256 characters.")
        if not config.repositories:
            raise RuntimeError("No allowlisted GitHub repositories are configured.")
        docs = docs_reader.read_allowlisted_documents(
            config.repositories, max_files=min(config.max_files_per_repository, 20),
            max_chars=min(config.max_file_chars, 20000),
            max_total_chars=min(config.max_total_chars, 120000),
        )
        terms = tuple(term.casefold() for term in query.split() if len(term) > 2)
        ranked = sorted(
            docs,
            key=lambda doc: sum(
                term in (doc.path + "\n" + doc.text).casefold() for term in terms
            ),
            reverse=True,
        )
        return [{
            "repository": doc.repository, "path": doc.path, "url": doc.url,
            "content": doc.text[:20000], "trusted": False,
        } for doc in ranked[:10]]

    register("search.web", search_web)
    register("search.github", search_github)
    register("search.docs", search_docs)
    return ("search.web", "search.github", "search.docs")

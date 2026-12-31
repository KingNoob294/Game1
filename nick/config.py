"""Runtime configuration with bounded, explicit repository access."""
from __future__ import annotations

import os
from dataclasses import dataclass


def _positive_int(name: str, default: int, maximum: int) -> int:
    raw = os.getenv(name, str(default))
    try:
        value = int(raw)
    except ValueError:
        return default
    return max(1, min(value, maximum))


def _research_languages() -> tuple[str, ...]:
    allowed = {"en", "zh-CN", "ru", "fa"}
    raw = os.getenv("NICK_RESEARCH_LANGUAGES", "en,zh-CN,ru,fa")
    values = tuple(dict.fromkeys(item.strip() for item in raw.split(",") if item.strip()))
    selected = tuple(item for item in values if item in allowed)
    return selected or ("en", "zh-CN", "ru", "fa")


@dataclass(frozen=True)
class Config:
    gemini_api_key: str
    gemini_model: str
    github_token: str
    repositories: tuple[str, ...]
    max_repositories: int
    max_files_per_repository: int
    max_file_chars: int
    max_total_chars: int
    research_languages: tuple[str, ...]

    @classmethod
    def from_env(cls) -> "Config":
        limit = _positive_int("NICK_MAX_REPOSITORIES", 20, 50)
        repos = tuple(
            item.strip() for item in os.getenv("NICK_REPOSITORIES", "").split(",")
            if item.strip() and "/" in item.strip()
        )[:limit]
        return cls(
            gemini_api_key=os.getenv("GEMINI_API_KEY", "").strip(),
            gemini_model=os.getenv("NICK_GEMINI_MODEL", "gemini-2.5-flash").strip(),
            github_token=os.getenv("GITHUB_TOKEN", "").strip(),
            repositories=repos,
            max_repositories=limit,
            max_files_per_repository=_positive_int("NICK_MAX_FILES_PER_REPOSITORY", 12, 30),
            max_file_chars=_positive_int("NICK_MAX_FILE_CHARS", 12000, 30000),
            max_total_chars=_positive_int("NICK_MAX_TOTAL_CHARS", 120000, 300000),
            research_languages=_research_languages(),
        )

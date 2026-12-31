"""Read-only GitHub discovery and bounded documentation retrieval."""
from __future__ import annotations

import base64
import json
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass


class GitHubError(RuntimeError):
    pass


@dataclass(frozen=True)
class SourceDocument:
    repository: str
    path: str
    url: str
    text: str


class GitHubReader:
    API = "https://api.github.com"

    def __init__(self, token: str = ""):
        self._token = token

    def _get(self, url: str):
        headers = {
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "NICK-Agent-Foundation",
        }
        if self._token:
            headers["Authorization"] = "Bearer " + self._token
        req = urllib.request.Request(url, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=30) as response:
                return json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            raise GitHubError(f"GitHub HTTP {exc.code} while reading {url}") from None
        except (urllib.error.URLError, TimeoutError) as exc:
            raise GitHubError(f"GitHub network error: {exc}") from None

    def list_repositories(self, limit: int = 20) -> list[dict]:
        if not self._token:
            raise GitHubError("GITHUB_TOKEN is required to discover account repositories.")
        data = self._get(
            self.API + "/user/repos?visibility=all&affiliation=owner,collaborator,organization_member"
            "&sort=updated&direction=desc&per_page=" + str(max(1, min(limit, 50)))
        )
        return [
            {"full_name": item["full_name"], "private": item["private"],
             "default_branch": item["default_branch"], "html_url": item["html_url"]}
            for item in data if isinstance(item, dict) and "full_name" in item
        ]

    @staticmethod
    def _documentation_candidate(path: str) -> bool:
        lower = path.lower()
        name = lower.rsplit("/", 1)[-1]
        return (
            name in {"readme.md", "agents.md", "contributing.md", "architecture.md"}
            or lower.startswith(("docs/", "documentation/", ".github/"))
            and lower.endswith((".md", ".mdx", ".txt", ".rst", ".yml", ".yaml"))
        )

    def read_allowlisted_documents(
        self, repositories: tuple[str, ...], max_files: int = 12,
        max_chars: int = 12000, max_total_chars: int = 120000
    ) -> list[SourceDocument]:
        documents: list[SourceDocument] = []
        remaining = max_total_chars
        for full_name in repositories:
            if remaining <= 0:
                break
            parts = full_name.split("/", 1)
            if len(parts) != 2 or not all(parts):
                continue
            owner, repo = parts
            metadata = self._get(f"{self.API}/repos/{owner}/{repo}")
            branch = metadata.get("default_branch", "main")
            tree = self._get(
                f"{self.API}/repos/{owner}/{repo}/git/trees/"
                + urllib.parse.quote(branch, safe="") + "?recursive=1"
            )
            candidates = [
                item for item in tree.get("tree", [])
                if item.get("type") == "blob" and self._documentation_candidate(item.get("path", ""))
            ][:max_files]
            for item in candidates:
                if remaining <= 0:
                    break
                file_meta = self._get(
                    f"{self.API}/repos/{owner}/{repo}/contents/"
                    + urllib.parse.quote(item["path"], safe="/")
                    + "?ref=" + urllib.parse.quote(branch, safe="")
                )
                if file_meta.get("encoding") != "base64" or not file_meta.get("content"):
                    continue
                try:
                    raw = base64.b64decode(file_meta["content"]).decode("utf-8", errors="replace")
                except (ValueError, TypeError):
                    continue
                text = raw[:min(max_chars, remaining)]
                remaining -= len(text)
                documents.append(SourceDocument(
                    repository=full_name, path=item["path"],
                    url=file_meta.get("html_url", ""), text=text,
                ))
        return documents

"""Gemini REST adapter with bounded, capability-gated function calling."""
from __future__ import annotations

import json
import urllib.error
import urllib.request
from urllib.parse import quote


class ProviderError(RuntimeError):
    pass


class GeminiProvider:
    def __init__(self, api_key: str, model: str):
        if not api_key:
            raise ProviderError("GEMINI_API_KEY is not configured.")
        if not isinstance(model, str) or not model.strip():
            raise ProviderError("A Gemini model name is required.")
        self._api_key = api_key
        self.model = model

    def _request(self, payload: dict) -> dict:
        url = (
            "https://generativelanguage.googleapis.com/v1beta/models/"
            + quote(self.model, safe="") + ":generateContent"
        )
        request = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json", "x-goog-api-key": self._api_key},
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=90) as response:
                return json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            raise ProviderError(f"Gemini HTTP {exc.code}.") from None
        except (urllib.error.URLError, TimeoutError, ValueError) as exc:
            raise ProviderError(f"Gemini request failed: {type(exc).__name__}.") from None

    @staticmethod
    def _candidate(data: dict) -> dict:
        try:
            candidate = data["candidates"][0]
            if not isinstance(candidate, dict) or not isinstance(candidate.get("content"), dict):
                raise TypeError
            return candidate
        except (KeyError, IndexError, TypeError):
            raise ProviderError("Gemini returned an unexpected response shape.") from None

    def generate(self, prompt: str) -> str:
        data = self._request({
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.2, "maxOutputTokens": 4096},
        })
        try:
            parts = self._candidate(data)["content"]["parts"]
            return "".join(
                part.get("text", "") for part in parts if isinstance(part, dict)
            ).strip()
        except (KeyError, TypeError):
            raise ProviderError("Gemini returned an unexpected response shape.") from None

    def generate_with_tools(
        self, prompt: str, declarations: tuple[dict, ...] | list[dict],
        execute_tool, *, max_rounds: int = 4, max_tool_calls: int = 8,
    ) -> str:
        """Run a bounded Gemini function-call loop; the host owns every handler."""
        if not isinstance(prompt, str) or not prompt.strip():
            raise ValueError("prompt must be non-empty text")
        if not isinstance(declarations, (tuple, list)) or not declarations:
            raise ValueError("at least one tool declaration is required")
        if not callable(execute_tool):
            raise TypeError("execute_tool must be callable")
        if type(max_rounds) is not int or not 1 <= max_rounds <= 8:
            raise ValueError("max_rounds must be between 1 and 8")
        if type(max_tool_calls) is not int or not 1 <= max_tool_calls <= 16:
            raise ValueError("max_tool_calls must be between 1 and 16")
        names = []
        for declaration in declarations:
            if not isinstance(declaration, dict) or not isinstance(declaration.get("name"), str):
                raise ValueError("invalid tool declaration")
            names.append(declaration["name"])
        if len(names) != len(set(names)):
            raise ValueError("tool declaration names must be unique")

        contents = [{"role": "user", "parts": [{"text": prompt}]}]
        calls_used = 0
        for _ in range(max_rounds):
            data = self._request({
                "contents": contents,
                "tools": [{"functionDeclarations": list(declarations)}],
                "toolConfig": {"functionCallingConfig": {"mode": "AUTO"}},
                "generationConfig": {"temperature": 0.2, "maxOutputTokens": 4096},
            })
            candidate = self._candidate(data)
            model_content = candidate["content"]
            parts = model_content.get("parts", [])
            if not isinstance(parts, list):
                raise ProviderError("Gemini returned invalid content parts.")
            calls = [part["functionCall"] for part in parts
                     if isinstance(part, dict) and isinstance(part.get("functionCall"), dict)]
            if not calls:
                answer = "".join(
                    part.get("text", "") for part in parts if isinstance(part, dict)
                ).strip()
                if not answer:
                    raise ProviderError("Gemini returned neither text nor a function call.")
                return answer

            if calls_used + len(calls) > max_tool_calls:
                raise ProviderError("Gemini tool-call limit exceeded.")
            validated_calls = []
            for call in calls:
                name = call.get("name")
                arguments = call.get("args", {})
                if not isinstance(name, str) or name not in names or not isinstance(arguments, dict):
                    raise ProviderError("Gemini requested an undeclared or malformed tool.")
                validated_calls.append((name, arguments))
            contents.append(model_content)
            responses = []
            for name, arguments in validated_calls:
                calls_used += 1
                try:
                    result = execute_tool(name, arguments)
                    serialized = json.dumps(result, ensure_ascii=False, default=str)
                    if len(serialized) > 16000:
                        response = {"error": "tool_result_too_large"}
                    else:
                        response = {"result": json.loads(serialized)}
                except Exception as exc:
                    response = {"error": type(exc).__name__}
                responses.append({"functionResponse": {"name": name, "response": response}})
            contents.append({"role": "user", "parts": responses})

        raise ProviderError("Gemini tool-call round limit exceeded.")

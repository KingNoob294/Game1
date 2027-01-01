"""Gemini REST adapter with bounded requests and generation deadlines."""
from __future__ import annotations
import json, time, urllib.error, urllib.request
from urllib.parse import quote

class ProviderError(RuntimeError):
    pass

class GeminiProvider:
    def __init__(self, api_key: str, model: str, *, request_timeout_seconds: float = 90, generation_timeout_seconds: float = 240):
        if not api_key:
            raise ProviderError("GEMINI_API_KEY is not configured.")
        if not isinstance(model, str) or not model.strip():
            raise ProviderError("A Gemini model name is required.")
        for name, value, maximum in (("request_timeout_seconds", request_timeout_seconds, 180), ("generation_timeout_seconds", generation_timeout_seconds, 270)):
            if type(value) not in (int, float) or not 0.1 <= value <= maximum:
                raise ValueError(f"{name} must be between 0.1 and {maximum} seconds.")
        self._api_key, self.model = api_key, model
        self.request_timeout_seconds = float(request_timeout_seconds)
        self.generation_timeout_seconds = float(generation_timeout_seconds)

    def _new_deadline(self):
        return time.monotonic() + self.generation_timeout_seconds

    def _remaining(self, deadline):
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise ProviderError("Gemini generation deadline exceeded.")
        return min(self.request_timeout_seconds, remaining)

    def _request(self, payload: dict, *, deadline: float) -> dict:
        url = "https://generativelanguage.googleapis.com/v1beta/models/" + quote(self.model, safe="") + ":generateContent"
        request = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"), headers={"Content-Type":"application/json","x-goog-api-key":self._api_key}, method="POST")
        try:
            with urllib.request.urlopen(request, timeout=self._remaining(deadline)) as response:
                data = json.loads(response.read().decode("utf-8"))
            self._remaining(deadline)
            return data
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
        if not isinstance(prompt, str) or not prompt.strip():
            raise ValueError("prompt must be non-empty text")
        deadline = self._new_deadline()
        data = self._request({"contents":[{"role":"user","parts":[{"text":prompt}]}],"generationConfig":{"temperature":0.2,"maxOutputTokens":4096}}, deadline=deadline)
        try:
            answer = "".join(part.get("text","") for part in self._candidate(data)["content"]["parts"] if isinstance(part,dict)).strip()
            self._remaining(deadline)
            return answer
        except (KeyError, TypeError):
            raise ProviderError("Gemini returned an unexpected response shape.") from None

    def generate_with_tools(self, prompt: str, declarations: tuple[dict,...] | list[dict], execute_tool, *, max_rounds: int = 4, max_tool_calls: int = 8) -> str:
        """Bound model HTTP requests and the total generation loop.

        Synchronous host tool callbacks are checked before and after invocation;
        Python cannot safely interrupt an arbitrary callback already running.
        Such tools must enforce their own execution timeout.
        """
        if not isinstance(prompt,str) or not prompt.strip(): raise ValueError("prompt must be non-empty text")
        if not isinstance(declarations,(tuple,list)) or not declarations: raise ValueError("at least one tool declaration is required")
        if not callable(execute_tool): raise TypeError("execute_tool must be callable")
        if type(max_rounds) is not int or not 1 <= max_rounds <= 8: raise ValueError("max_rounds must be between 1 and 8")
        if type(max_tool_calls) is not int or not 1 <= max_tool_calls <= 16: raise ValueError("max_tool_calls must be between 1 and 16")
        names=[]
        for declaration in declarations:
            if not isinstance(declaration,dict) or not isinstance(declaration.get("name"),str): raise ValueError("invalid tool declaration")
            names.append(declaration["name"])
        if len(names)!=len(set(names)): raise ValueError("tool declaration names must be unique")
        deadline=self._new_deadline()
        contents=[{"role":"user","parts":[{"text":prompt}]}]
        calls_used=0
        for _ in range(max_rounds):
            data=self._request({"contents":contents,"tools":[{"functionDeclarations":list(declarations)}],"toolConfig":{"functionCallingConfig":{"mode":"AUTO"}},"generationConfig":{"temperature":0.2,"maxOutputTokens":4096}},deadline=deadline)
            candidate=self._candidate(data); model_content=candidate["content"]; parts=model_content.get("parts",[])
            if not isinstance(parts,list): raise ProviderError("Gemini returned invalid content parts.")
            calls=[part["functionCall"] for part in parts if isinstance(part,dict) and isinstance(part.get("functionCall"),dict)]
            if not calls:
                answer="".join(part.get("text","") for part in parts if isinstance(part,dict)).strip()
                if not answer: raise ProviderError("Gemini returned neither text nor a function call.")
                self._remaining(deadline); return answer
            if calls_used+len(calls)>max_tool_calls: raise ProviderError("Gemini tool-call limit exceeded.")
            validated=[]
            for call in calls:
                name=call.get("name"); arguments=call.get("args",{})
                if not isinstance(name,str) or name not in names or not isinstance(arguments,dict): raise ProviderError("Gemini requested an undeclared or malformed tool.")
                validated.append((name,arguments))
            contents.append(model_content); responses=[]
            for name,arguments in validated:
                self._remaining(deadline); calls_used+=1
                try:
                    result=execute_tool(name,arguments)
                    self._remaining(deadline)
                    serialized=json.dumps(result,ensure_ascii=False,default=str)
                    response={"error":"tool_result_too_large"} if len(serialized)>16000 else {"result":json.loads(serialized)}
                except ProviderError: raise
                except Exception as exc: response={"error":type(exc).__name__}
                responses.append({"functionResponse":{"name":name,"response":response}})
            contents.append({"role":"user","parts":responses})
        raise ProviderError("Gemini tool-call round limit exceeded.")

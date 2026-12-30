from pathlib import Path
import json
import re
import sys

ROOT = Path(__file__).resolve().parents[2]
AGENTS = ROOT / ".github" / "agents"
REQUIRED = {
    "nick-core.agent.md", "nick-research.agent.md", "nick-architect.agent.md",
    "nick-developer.agent.md", "nick-qa.agent.md", "nick-performance-security.agent.md"
}
SCHEMAS = ["source.schema.json", "observation.schema.json", "requirement.schema.json"]
TEMPLATES = ["source.example.json", "observation.example.json", "requirement.example.json"]

def check(condition, message):
    print(("PASS: " if condition else "FAIL: ") + message)
    return condition

def main():
    ok = True
    existing = {p.name for p in AGENTS.glob("*.agent.md")}
    ok &= check(REQUIRED <= existing, "all six NICK agent profiles exist")
    for name in REQUIRED:
        content = (AGENTS / name).read_text(encoding="utf-8") if (AGENTS / name).is_file() else ""
        ok &= check(len(content.strip()) > 120, f"{name} has substantive instructions")
    for name in SCHEMAS:
        path = ROOT / "schemas" / name
        try:
            schema = json.loads(path.read_text(encoding="utf-8"))
            ok &= check(schema.get("type") == "object", f"{name} is valid JSON object schema")
        except (OSError, json.JSONDecodeError):
            ok &= check(False, f"{name} parses as JSON")
    for name in TEMPLATES:
        path = ROOT / "templates" / name
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            ok &= check(bool(data), f"{name} is valid JSON")
        except (OSError, json.JSONDecodeError):
            ok &= check(False, f"{name} parses as JSON")
    req_schema = json.loads((ROOT / "schemas/requirement.schema.json").read_text(encoding="utf-8"))
    ok &= check(set(req_schema["properties"]["status"]["enum"]) == {"CONFIRMED", "OPEN", "PROPOSAL", "OBSERVATION"}, "requirement lifecycle states are explicit")
    if not ok:
        return 1
    print("Agent registry audit passed.")
    return 0

if __name__ == "__main__":
    sys.exit(main())

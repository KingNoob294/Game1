from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
CHARTER = ROOT / "docs" / "PROJECT_CHARTER_FA.md"
ARCH = ROOT / "docs" / "ARCHITECTURE_V1_FA.md"
AGENTS = ROOT / "AGENTS.md"

required = [CHARTER, ARCH, AGENTS]
missing = [str(p.relative_to(ROOT)) for p in required if not p.is_file()]
if missing:
    print("FAIL: missing required governance files:", ", ".join(missing))
    sys.exit(1)

text = "\n".join(p.read_text(encoding="utf-8") for p in required)
checks = {
    "aircraft cannot capture territory": "هواپیماها تحت هیچ شرایطی منطقه تصرف نمی‌کنند" in text or "هواپیما قلمرو تصرف نمی‌کند" in text,
    "territory capture is ground-only": "تصرف منطقه فقط با نیروی زمینی" in text or "تصرف فقط با نیروی زمینی" in text,
    "workers do not become soldiers": "کارگران به سرباز تبدیل نمی‌شوند" in text,
    "offline single-player": "کاملاً آفلاین" in text,
    "unknown values remain open": "موارد باز" in text,
}
failed = [name for name, ok in checks.items() if not ok]
for name, ok in checks.items():
    print(("PASS" if ok else "FAIL") + ": " + name)
if failed:
    sys.exit(1)
print("Policy audit passed.")

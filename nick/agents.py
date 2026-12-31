"""Declarative registry for NICK specialist agent profiles.

Profiles describe target responsibilities and capability boundaries. They do not
create independent model sessions or grant runtime permissions by themselves.
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class AgentProfile:
    agent_id: str
    display_name: str
    mission: str
    capabilities: tuple[str, ...]
    restrictions: tuple[str, ...]
    memory_scope: str = "task"
    writes_workspace: bool = False


_PROFILES = (
    AgentProfile("CORE", "مدیر اجرایی",
        "تقسیم وظایف، هماهنگی نقش‌ها، کنترل وابستگی‌ها و گزارش وضعیت.",
        ("task.plan", "task.route", "workflow.review", "report.compose"),
        ("game_rules.confirm", "qa.override", "security.override", "un gated merge")),
    AgentProfile("RESEARCH", "پژوهشگر",
        "جست‌وجو و ارزیابی شواهد از وب، GitHub، اسناد و دانش محلی.",
        ("search.web", "search.github", "search.docs", "knowledge.read", "evidence.record"),
        ("workspace.write", "code.execute", "secret.read")),
    AgentProfile("ARCHITECT", "معمار نرم‌افزار",
        "طراحی معماری، قرارداد ماژول‌ها، وابستگی‌ها و تصمیم‌های فنی.",
        ("knowledge.read", "design.propose", "decision.propose"),
        ("game_rules.confirm", "secret.read")),
    AgentProfile("DEVELOPER", "توسعه‌دهنده زیرساخت",
        "پیاده‌سازی زیرساخت NICK، اتصال‌ها، ذخیره‌سازی و ابزارهای عمومی.",
        ("knowledge.read", "workspace.propose", "tests.run"),
        ("secret.read", "policy.change", "un gated merge"), writes_workspace=True),
    AgentProfile("GAME_ANDROID", "توسعه‌دهنده بازی و اندروید",
        "توسعه Godot/GDScript، منطق بازی، کارایی و بسته‌بندی Android.",
        ("knowledge.read", "workspace.propose", "godot.test", "android.build"),
        ("aircraft.capture_territory", "workers.convert_to_soldiers",
         "invent.open.game.rules", "un gated merge"), writes_workspace=True),
    AgentProfile("GAME_ART", "طراح هنری و UI/UX",
        "تولید و نگهداری دارایی‌های بصری، نقشه، رابط و انیمیشن بازی.",
        ("knowledge.read", "asset.create", "asset.edit", "asset.validate", "workspace.propose"),
        ("unlicensed.asset.use", "invent.visual.standard", "un gated merge"),
        writes_workspace=True),
    AgentProfile("QA", "تضمین کیفیت",
        "طراحی و اجرای مستقل آزمون‌ها و ثبت نقص‌های بازتولیدپذیر.",
        ("knowledge.read", "tests.design", "tests.run", "defect.report"),
        ("qa.self_approve", "production.write", "security.override")),
    AgentProfile("SECURITY", "امنیت",
        "بازبینی امنیتی کد، ابزارها، اسرار، مجوزها و زنجیره تأمین.",
        ("knowledge.read", "security.audit", "threat.model", "security.block"),
        ("secret.disclose", "untrusted.execute", "security.finding.suppress")),
)

AGENT_PROFILES = {profile.agent_id: profile for profile in _PROFILES}
AGENT_ORDER = tuple(AGENT_PROFILES)


def get_agent_profile(agent_id: str) -> AgentProfile:
    """Return a registered profile or raise KeyError for unknown IDs."""
    return AGENT_PROFILES[agent_id]


def validate_agent_registry() -> None:
    """Fail fast on duplicate/invalid IDs or empty role contracts."""
    if len(AGENT_PROFILES) != len(_PROFILES):
        raise ValueError("Duplicate agent profile ID.")
    for key, profile in AGENT_PROFILES.items():
        if key != profile.agent_id or not key or not profile.mission:
            raise ValueError("Invalid agent profile identity or mission.")
        if not profile.capabilities or not profile.restrictions:
            raise ValueError(f"Incomplete capability contract: {key}")

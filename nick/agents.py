"""Declarative registry for NICK specialist agent profiles.

The profiles express maximum operational autonomy. Restrictions are limited to
security, project integrity, and confirmed game invariants. Runtime enforcement
must be implemented by the relevant tool broker; metadata alone grants no access.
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


_COMMON_GUARDRAILS = (
    "security.no_secret_disclosure",
    "security.no_untrusted_execution",
    "project.no_destructive_unrecoverable_change",
    "project.no_gate_bypass",
    "game_rules.no_unapproved_change",
)

_PROFILES = (
    AgentProfile("CORE", "مدیر اجرایی",
        "تقسیم وظایف، هماهنگی نقش‌ها، کنترل وابستگی‌ها و گزارش وضعیت.",
        ("model.generate", "task.plan", "task.route", "workflow.review", "report.compose",
         "search.web", "search.github", "search.docs", "knowledge.read", "workspace.read", "workspace.list", "workspace.diff", "workspace.validate"),
        _COMMON_GUARDRAILS + ("workflow.no_gate_override",)),
    AgentProfile("RESEARCH", "پژوهشگر",
        "جست‌وجو و ارزیابی شواهد از وب، GitHub، اسناد و دانش محلی.",
        ("model.generate", "search.web", "search.github", "search.docs", "knowledge.read",
         "evidence.record", "report.compose", "workspace.read", "workspace.list", "workspace.diff", "workspace.validate"),
        _COMMON_GUARDRAILS + ("research.no_source_fabrication",)),
    AgentProfile("ARCHITECT", "معمار نرم‌افزار",
        "طراحی معماری، قرارداد ماژول‌ها، وابستگی‌ها و تصمیم‌های فنی.",
        ("model.generate", "knowledge.read", "search.web", "search.github", "search.docs",
         "design.propose", "decision.propose", "report.compose", "workspace.read", "workspace.list", "workspace.diff", "workspace.validate", "workspace.write"),
        _COMMON_GUARDRAILS + ("game_rules.open_items_require_user_decision",),
        writes_workspace=True),
    AgentProfile("DEVELOPER", "توسعه‌دهنده زیرساخت",
        "توسعه زیرساخت NICK، اتصال‌ها، ذخیره‌سازی و ابزارهای عمومی.",
        ("model.generate", "knowledge.read", "search.web", "search.github", "search.docs",
         "workspace.propose", "workspace.read", "workspace.list", "workspace.diff", "workspace.validate", "workspace.write", "tests.run", "ci.manage",
         "dependency.manage", "report.compose"),
        _COMMON_GUARDRAILS + ("project.no_unapproved_paid_service",),
        writes_workspace=True),
    AgentProfile("GAME_ANDROID", "توسعه‌دهنده بازی و اندروید",
        "توسعه Godot/GDScript، منطق بازی، کارایی و بسته‌بندی Android.",
        ("model.generate", "knowledge.read", "search.web", "search.github", "search.docs",
         "workspace.propose", "workspace.read", "workspace.list", "workspace.diff", "workspace.validate", "workspace.write", "godot.test", "android.build",
         "tests.run", "report.compose"),
        _COMMON_GUARDRAILS + (
            "game_rules.aircraft_never_capture_territory",
            "game_rules.workers_never_convert_to_soldiers",
            "game_rules.player_and_ai_rules_are_identical",
            "game_rules.unresolved_values_require_user_decision",
        ), writes_workspace=True),
    AgentProfile("GAME_ART", "طراح هنری و UI/UX",
        "تولید و نگهداری دارایی‌های بصری، نقشه، رابط و انیمیشن بازی.",
        ("model.generate", "knowledge.read", "search.web", "search.github", "search.docs",
         "asset.create", "asset.edit", "asset.validate", "workspace.propose",
         "workspace.read", "workspace.list", "workspace.diff", "workspace.validate", "workspace.write", "report.compose"),
        _COMMON_GUARDRAILS + ("assets.require_clear_license_and_provenance",),
        writes_workspace=True),
    AgentProfile("QA", "تضمین کیفیت",
        "طراحی و اجرای مستقل آزمون‌ها و ثبت نقص‌های بازتولیدپذیر.",
        ("model.generate", "knowledge.read", "search.web", "search.github", "search.docs",
         "tests.design", "tests.run", "godot.test", "defect.report", "workspace.propose",
         "workspace.read", "workspace.list", "workspace.diff", "workspace.validate", "report.compose"),
        _COMMON_GUARDRAILS + ("qa.never_fabricate_or_suppress_results",)),
    AgentProfile("SECURITY", "امنیت",
        "بازبینی امنیتی کد، ابزارها، اسرار، مجوزها و زنجیره تأمین.",
        ("model.generate", "knowledge.read", "search.web", "search.github", "search.docs",
         "security.audit", "threat.model", "security.block", "workspace.read", "workspace.list", "workspace.diff", "workspace.validate",
         "defect.report", "report.compose"),
        _COMMON_GUARDRAILS + ("security.findings_must_remain_auditable",)),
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

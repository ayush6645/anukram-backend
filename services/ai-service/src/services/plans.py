import json
from pathlib import Path
from uuid import UUID

from schemas.plans import Plan, Reply, Wish
from services import ai
from services.daily_limit import use_ai

WRITE_PLAN = (Path(__file__).parent.parent / "prompts" / "write_plan.md").read_text(encoding="utf-8")


def write(user_id: UUID, wish: Wish) -> Plan | None:
    """Gives nothing when the topic cannot be taught."""
    use_ai(user_id)
    reply = ai.ask([ai.text(WRITE_PLAN), ai.text(json.dumps(wish.model_dump(), ensure_ascii=False))], Reply)
    return shorten(Plan(title=reply.title, modules=reply.modules), wish.lessons) if reply.can_teach else None


def shorten(plan: Plan, most: int) -> Plan:
    """The AI does not count well. Lessons beyond the study days are left out."""
    for module in plan.modules:
        module.lessons = module.lessons[:most]
        most -= len(module.lessons)
    plan.modules = [module for module in plan.modules if module.lessons]
    return plan

from uuid import UUID

from fastapi import APIRouter, HTTPException, Request

from schemas.plans import LessonMark, NewPlan, Plan, PlanCard, PlanName, PlanStart
from services import plans

router = APIRouter(prefix="/plans")


@router.post("", status_code=201)
def save(plan: NewPlan, request: Request) -> dict[str, UUID]:
    return {"plan_id": plans.save(request.state.user_id, plan)}


@router.get("")
def my_plans(request: Request) -> list[PlanCard]:
    return plans.find_all(request.state.user_id)


@router.get("/{plan_id}")
def open_plan(plan_id: UUID, request: Request) -> Plan:
    return found(plans.find(request.state.user_id, plan_id))


@router.patch("/{plan_id}", status_code=204)
def rename(plan_id: UUID, plan: PlanName, request: Request) -> None:
    found(plans.rename(request.state.user_id, plan_id, plan.title))


@router.delete("/{plan_id}", status_code=204)
def delete(plan_id: UUID, request: Request) -> None:
    found(plans.delete(request.state.user_id, plan_id))


@router.post("/{plan_id}/start")
def start(plan_id: UUID, chosen: PlanStart, request: Request) -> Plan:
    return found(plans.start(request.state.user_id, plan_id, chosen.start_date))


@router.patch("/{plan_id}/lessons/{lesson_id}")
def mark_lesson(plan_id: UUID, lesson_id: UUID, mark: LessonMark, request: Request) -> Plan:
    plan = plans.mark_lesson(request.state.user_id, plan_id, lesson_id, mark.done)
    return found(plan, "This lesson does not exist, or its plan has not started.")


def found[T](result: T | None, problem: str = "This plan does not exist.") -> T:
    if not result:
        raise HTTPException(404, problem)
    return result

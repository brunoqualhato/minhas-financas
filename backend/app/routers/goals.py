from fastapi import APIRouter, Depends, HTTPException
from fastapi.encoders import jsonable_encoder
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from ..auth import current_owner
from ..crud import audit
from ..db import get_db
from ..models import FinancialGoal, GoalContribution
from ..schemas import ContributionInput, GoalInput, GoalSimulation
from ..services.import_comparison import import_history
from ..services.goals import capital_snapshot, projection, simulate, today

router = APIRouter(tags=["goals"])


def get_goal(db):
    return db.get(FinancialGoal, 1)


@router.get("/api/goals")
def read_goal(owner=Depends(current_owner), db=Depends(get_db)):
    goal = get_goal(db)
    if not goal:
        return None
    history = db.scalars(select(GoalContribution).where(GoalContribution.goal_id == goal.id)
                         .order_by(GoalContribution.paid_on.desc(), GoalContribution.id.desc())).all()
    return {**projection(db, goal, goal.config, today(owner)), "history": jsonable_encoder(history),
            "imports": import_history(db)}


@router.put("/api/goals")
def save_goal(data: GoalInput, owner=Depends(current_owner), db=Depends(get_db)):
    config = data.model_dump(mode="json")
    goal = get_goal(db)
    start = today(owner)
    if not goal:
        capital = capital_snapshot(db, config)["capital"]
        goal = FinancialGoal(id=1, config=config, created_on=start, baseline={
            "config": config, "capital": capital, "date": start.isoformat(),
            "projection": {k: v for k, v in simulate(config, capital, start).items() if k != "rows"},
        })
        db.add(goal)
    else:
        goal.config = config
    audit(db, "goal.save", "Objetivo e premissas atualizados")
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Plano criado em outra sessão; recarregue antes de salvar")
    return read_goal(owner, db)


@router.post("/api/goals/simulate")
def preview(data: GoalSimulation, owner=Depends(current_owner), db=Depends(get_db)):
    return {**projection(db, get_goal(db), data.config.model_dump(mode="json"), today(owner), data.extra),
            "imports": import_history(db)}


@router.post("/api/goals/contributions", status_code=201)
def record_contribution(data: ContributionInput, owner=Depends(current_owner), db=Depends(get_db)):
    goal = get_goal(db)
    if not goal:
        raise HTTPException(409, "Salve um objetivo antes de registrar aportes")
    if not goal.created_on <= data.paid_on <= today(owner):
        raise HTTPException(422, "Informe uma data entre a criação do plano e hoje")
    entry = GoalContribution(**data.model_dump(), goal_id=goal.id,
                             capital=capital_snapshot(db, goal.config)["capital"])
    db.add(entry)
    try:
        db.flush()
        audit(db, "goal.contribution", data.reference)
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Referência de aporte já registrada")
    return jsonable_encoder(entry)

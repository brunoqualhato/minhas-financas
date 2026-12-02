from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.encoders import jsonable_encoder
from ..auth import current_owner
from ..crud import audit
from ..db import get_db
from ..models import FinanceEntry
from ..schemas import FinanceInput
from ..services.finance import categories, monthly, today

router = APIRouter(prefix="/api/finance", tags=["finance"])


@router.get("")
def read_finances(month: str | None = Query(default=None, pattern=r"^\d{4}-\d{2}$"),
                  owner=Depends(current_owner), db=Depends(get_db)):
    try:
        result = monthly(db, month or today(owner).strftime("%Y-%m"))
    except ValueError:
        raise HTTPException(422, "Mês inválido; use AAAA-MM")
    return jsonable_encoder({**result, "available_categories": categories(db)})


@router.post("/entries", status_code=201)
def add_entry(data: FinanceInput, owner=Depends(current_owner), db=Depends(get_db)):
    row = FinanceEntry(**data.model_dump(), source="painel")
    db.add(row)
    db.flush()
    audit(db, "finance.create", str(row.id))
    db.commit()
    return jsonable_encoder(row)


def entry_or_404(db, entry_id):
    row = db.get(FinanceEntry, entry_id)
    if not row:
        raise HTTPException(404, "Lançamento não encontrado")
    return row


@router.put("/entries/{entry_id}")
def edit_entry(entry_id: int, data: FinanceInput, owner=Depends(current_owner), db=Depends(get_db)):
    row = entry_or_404(db, entry_id)
    for key, value in data.model_dump().items():
        setattr(row, key, value)
    audit(db, "finance.edit", str(row.id))
    db.commit()
    return jsonable_encoder(row)


@router.delete("/entries/{entry_id}")
def delete_entry(entry_id: int, owner=Depends(current_owner), db=Depends(get_db)):
    db.delete(entry_or_404(db, entry_id))
    audit(db, "finance.delete", str(entry_id))
    db.commit()
    return {"ok": True}

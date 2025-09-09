# app/routes/absences.py
from fastapi import APIRouter, HTTPException
from app.schemas.absence import AbsenceRequest
from app.services.absence import mark_absent

router = APIRouter()

@router.post("/", summary="Mark crew absent and auto-replace affected flights")
async def create_absence(req: AbsenceRequest):
    res = await mark_absent(req.crew_id, req.start_date, req.end_date, req.reason)
    if not res.get("ok"):
        raise HTTPException(status_code=400, detail=res)
    return res

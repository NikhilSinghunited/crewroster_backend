# app/routes/flights.py
from fastapi import APIRouter, HTTPException
from app.schemas.flight import DelayRequest
from app.services.roster import cancel_flight, delay_flight

router = APIRouter()

@router.post("/{flight_id}/cancel", summary="Cancel a flight and clear rosters")
async def post_cancel_flight(flight_id: int, reason: str | None = None):
    res = await cancel_flight(flight_id, reason)
    if not res.get("ok"):
        raise HTTPException(status_code=400, detail=res)
    return res

@router.post("/{flight_id}/delay", summary="Delay a flight and check DGCA rules")
async def post_delay_flight(flight_id: int, body: DelayRequest):
    res = await delay_flight(flight_id, body.minutes)
    if not res.get("ok"):
        raise HTTPException(status_code=400, detail=res)
    return res

# app/routes/crew.py
from fastapi import APIRouter, HTTPException
from app.db import get_pool
from app.services.roster import assign_to_flight
import aiomysql

router = APIRouter()

@router.get("/")
async def list_crew():
    pool = await get_pool()
    async with pool.acquire() as conn:
        async with conn.cursor(aiomysql.DictCursor) as cur:
            await cur.execute("SELECT id, crew_code, full_name, role, `rank`, base_airport, qualifications, phone, email, status FROM crew_members ORDER BY id")
            rows = await cur.fetchall()
            return rows

@router.post("/{crew_id}/toggle-availability")
async def toggle_availability(crew_id: int):
    pool = await get_pool()
    async with pool.acquire() as conn:
        async with conn.cursor() as cur:
            await cur.execute("SELECT status FROM crew_members WHERE id=%s", (crew_id,))
            r = await cur.fetchone()
            if not r:
                raise HTTPException(status_code=404, detail="crew not found")
            current = r[0]
            new = "inactive" if current == "active" else "active"
            await cur.execute("UPDATE crew_members SET status=%s WHERE id=%s", (new, crew_id))
            await cur.execute("INSERT INTO audit_logs (actor, action, details, created_at) VALUES (%s,%s,%s,%s)",
                              ("system", "toggle_availability", f"Set crew {crew_id} status to {new}", datetime.utcnow()))
            await conn.commit()
            return {"ok": True, "status": new}

@router.post("/assign")
async def assign(payload: dict):
    # payload: { "flight_id": int, "crew_id": int, "role_on_flight": "Captain" }
    try:
        flight_id = int(payload["flight_id"])
        crew_id = int(payload["crew_id"])
        role_on_flight = str(payload.get("role_on_flight", ""))
    except Exception:
        raise HTTPException(status_code=400, detail="invalid payload")
    res = await assign_to_flight(flight_id, crew_id, role_on_flight)
    if not res.get("ok"):
        raise HTTPException(status_code=400, detail=res)
    return res

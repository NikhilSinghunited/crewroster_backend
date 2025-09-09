# app/routes/rosters.py
from fastapi import APIRouter, HTTPException
from app.db import get_pool
import aiomysql

router = APIRouter()

@router.get("/{flight_id}")
async def get_roster(flight_id: int):
    pool = await get_pool()
    async with pool.acquire() as conn:
        async with conn.cursor(aiomysql.DictCursor) as cur:
            await cur.execute("""
                SELECT r.id, r.flight_id, r.crew_id, r.role_on_flight, r.status,
                       cm.full_name, cm.role as crew_role, cm.rank, cm.base_airport
                FROM rosters r
                JOIN crew_members cm ON cm.id = r.crew_id
                WHERE r.flight_id=%s
            """, (flight_id,))
            rows = await cur.fetchall()
            return {"flight_id": flight_id, "roster": rows}

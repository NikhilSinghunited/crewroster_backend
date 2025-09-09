# app/services/absence.py
from datetime import datetime
import aiomysql
from app.db import get_pool
from app.services.roster import auto_replace

async def mark_absent(crew_id: int, start_date: str, end_date: str, reason: str | None = None):
    pool = await get_pool()
    async with pool.acquire() as conn:
        async with conn.cursor(aiomysql.DictCursor) as cur:
            await cur.execute("""
                INSERT INTO crew_leaves (crew_id, leave_type, start_date, end_date, status, reason, approved_by, applied_at)
                VALUES (%s,'sick',%s,%s,'approved',%s,%s,%s)
            """, (crew_id, start_date, end_date, reason or "unspecified", "system", datetime.utcnow()))

            await cur.execute("""
                SELECT DISTINCT r.flight_id, f.flight_date
                FROM rosters r
                JOIN flights f ON r.flight_id = f.id
                WHERE r.crew_id=%s AND f.flight_date BETWEEN %s AND %s
            """, (crew_id, start_date, end_date))
            rows = await cur.fetchall()
            flights = [r["flight_id"] for r in rows]

            replacements = []
            for fid in flights:
                res = await auto_replace(fid, crew_id)
                replacements.append(res)

            await conn.commit()
            return {"ok": True, "crew_id": crew_id, "flights": flights, "replacements": replacements}

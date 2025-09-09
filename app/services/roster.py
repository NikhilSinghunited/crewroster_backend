# app/services/roster.py
from datetime import datetime
from typing import Optional
import aiomysql
from app.db import get_pool

MAX_DUTY_HOURS_PILOT = 8
MAX_DUTY_HOURS_CABIN = 10

async def auto_replace(flight_id: int, absent_crew_id: int):
    """
    Basic replacement algorithm:
    - try same role + qualification for aircraft
    - avoid those already assigned to this flight
    - avoid those on leave on the flight date
    """
    pool = await get_pool()
    async with pool.acquire() as conn:
        async with conn.cursor(aiomysql.DictCursor) as cur:
            await cur.execute("SELECT * FROM flights WHERE id=%s", (flight_id,))
            flight = await cur.fetchone()
            if not flight:
                return {"ok": False, "reason": "flight not found"}
            flight_date = flight["flight_date"]
            aircraft = flight["aircraft_type"]

            # absent crew details
            await cur.execute("SELECT id, role, `rank`, qualifications FROM crew_members WHERE id=%s", (absent_crew_id,))
            absent = await cur.fetchone()
            if not absent:
                return {"ok": False, "reason": "absent crew not found"}
            role = absent["role"]
            rank = absent.get("rank") or ""

            qual_pattern = f'%"{aircraft}"%'

            # try candidate with same rank first (for pilots)
            if role == "pilot" and rank:
                await cur.execute("""
                    SELECT id, full_name, `rank`, qualifications
                    FROM crew_members
                    WHERE role=%s AND qualifications LIKE %s
                      AND id NOT IN (SELECT crew_id FROM rosters WHERE flight_id=%s)
                    AND `status`='active'
                    AND id NOT IN (SELECT crew_id FROM crew_leaves WHERE NOT (end_date < %s OR start_date > %s))
                    LIMIT 1
                """, (role, qual_pattern, flight_id, flight_date, flight_date))
                candidate = await cur.fetchone()
            else:
                candidate = None

            # relax to any qualified candidate
            if not candidate:
                await cur.execute("""
                    SELECT id, full_name, `rank`, qualifications
                    FROM crew_members
                    WHERE role=%s AND qualifications LIKE %s
                      AND id NOT IN (SELECT crew_id FROM rosters WHERE flight_id=%s)
                    AND `status`='active'
                    AND id NOT IN (SELECT crew_id FROM crew_leaves WHERE NOT (end_date < %s OR start_date > %s))
                    LIMIT 1
                """, (role, qual_pattern, flight_id, flight_date, flight_date))
                candidate = await cur.fetchone()

            # relax to any same-role candidate
            if not candidate:
                await cur.execute("""
                    SELECT id, full_name, `rank`, qualifications
                    FROM crew_members
                    WHERE role=%s
                      AND id NOT IN (SELECT crew_id FROM rosters WHERE flight_id=%s)
                    AND `status`='active'
                    AND id NOT IN (SELECT crew_id FROM crew_leaves WHERE NOT (end_date < %s OR start_date > %s))
                    LIMIT 1
                """, (role, flight_id, flight_date, flight_date))
                candidate = await cur.fetchone()

            if not candidate:
                return {"ok": False, "reason": "no candidate"}

            cand_id = candidate["id"]

            # update roster rows for that flight where absent_crew_id was present
            await cur.execute("UPDATE rosters SET crew_id=%s WHERE flight_id=%s AND crew_id=%s", (cand_id, flight_id, absent_crew_id))

            # audit log
            detail = f"Auto-replaced crew {absent_crew_id} with {cand_id} on flight {flight_id}"
            await cur.execute("INSERT INTO audit_logs (actor, action, details, created_at) VALUES (%s,%s,%s,%s)",
                              ("system", "auto_replace", detail, datetime.utcnow()))
            await conn.commit()
            return {"ok": True, "replaced_with": cand_id, "candidate": candidate}

async def cancel_flight(flight_id: int, reason: Optional[str] = None):
    pool = await get_pool()
    async with pool.acquire() as conn:
        async with conn.cursor() as cur:
            await cur.execute("UPDATE flights SET status='cancelled' WHERE id=%s", (flight_id,))
            await cur.execute("INSERT INTO disruptions (flight_id, type, reported_at, reason) VALUES (%s,'cancel',%s,%s)",
                              (flight_id, datetime.utcnow(), reason or "Flight cancelled"))
            await cur.execute("DELETE FROM rosters WHERE flight_id=%s", (flight_id,))
            await conn.commit()
            return {"ok": True}

async def delay_flight(flight_id: int, minutes: int):
    pool = await get_pool()
    async with pool.acquire() as conn:
        async with conn.cursor(aiomysql.DictCursor) as cur:
            await cur.execute("""
                UPDATE flights
                SET dep_time = DATE_ADD(dep_time, INTERVAL %s MINUTE),
                    arr_time = DATE_ADD(arr_time, INTERVAL %s MINUTE),
                    status='delayed'
                WHERE id=%s
            """, (minutes, minutes, flight_id))
            await cur.execute("INSERT INTO disruptions (flight_id, type, reported_at, reason) VALUES (%s,'delay',%s,%s)",
                              (flight_id, datetime.utcnow(), f"Delayed by {minutes} minutes"))
            await cur.execute("SELECT crew_id FROM rosters WHERE flight_id=%s", (flight_id,))
            rows = await cur.fetchall()
            crew_ids = [r["crew_id"] for r in rows]
            replaced = []
            for cid in crew_ids:
                await cur.execute("SELECT IFNULL(SUM(total_minutes),0) AS minutes FROM duty_blocks WHERE crew_id=%s", (cid,))
                mm = await cur.fetchone()
                minutes_sum = mm["minutes"] if mm else 0
                total_hours = minutes_sum / 60.0
                await cur.execute("SELECT role FROM crew_members WHERE id=%s", (cid,))
                rr = await cur.fetchone()
                role = rr["role"] if rr else "cabin"
                maxh = MAX_DUTY_HOURS_PILOT if role == "pilot" else MAX_DUTY_HOURS_CABIN
                if total_hours > maxh:
                    res = await auto_replace(flight_id, cid)
                    replaced.append(res)
            await conn.commit()
            return {"ok": True, "replaced": replaced}

async def assign_to_flight(flight_id: int, crew_id: int, role_on_flight: str, created_by: str = "system"):
    pool = await get_pool()
    async with pool.acquire() as conn:
        async with conn.cursor() as cur:
            # check exists
            await cur.execute("SELECT 1 FROM rosters WHERE flight_id=%s AND crew_id=%s", (flight_id, crew_id))
            if await cur.fetchone():
                return {"ok": False, "reason": "already assigned"}
            await cur.execute("INSERT INTO rosters (flight_id, crew_id, role_on_flight, created_by) VALUES (%s,%s,%s,%s)",
                              (flight_id, crew_id, role_on_flight, created_by))
            await cur.execute("INSERT INTO audit_logs (actor, action, details, created_at) VALUES (%s,%s,%s,%s)",
                              ("system", "assign", f"Assigned crew {crew_id} to flight {flight_id} as {role_on_flight}", datetime.utcnow()))
            await conn.commit()
            return {"ok": True}

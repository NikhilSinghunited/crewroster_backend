# app/routes/approvals.py
from fastapi import APIRouter, HTTPException
from app.db import get_pool
import aiomysql
from datetime import datetime

router = APIRouter(prefix="/crew_requests", tags=["approvals"])

@router.get("/")
async def list_requests():
    pool = await get_pool()
    async with pool.acquire() as conn:
        async with conn.cursor(aiomysql.DictCursor) as cur:
            await cur.execute("""
                SELECT cr.id, cr.crew_id, cm.full_name as requester_name, cr.request_type, cr.request_data, cr.requested_at, cr.status
                FROM crew_requests cr
                LEFT JOIN crew_members cm ON cm.id = cr.crew_id
                ORDER BY cr.requested_at DESC
            """)
            rows = await cur.fetchall()
            return rows

@router.post("/{req_id}/approve")
async def approve_request(req_id: int):
    pool = await get_pool()
    async with pool.acquire() as conn:
        async with conn.cursor() as cur:
            await cur.execute("SELECT id, request_type, request_data, crew_id FROM crew_requests WHERE id=%s", (req_id,))
            r = await cur.fetchone()
            if not r:
                raise HTTPException(status_code=404, detail="request not found")
            await cur.execute("UPDATE crew_requests SET status='approved' WHERE id=%s", (req_id,))
            await cur.execute("INSERT INTO audit_logs (actor, action, details, created_at) VALUES (%s,%s,%s,%s)",
                              ("manager", "approve_request", f"Approved request {req_id}", datetime.utcnow()))
            # Optionally: trigger follow-up actions depending on type
            # e.g. if request_type == 'assignment' and request_data contains flight info, you could call assign_to_flight
            await conn.commit()
            return {"ok": True, "id": req_id}

@router.post("/{req_id}/reject")
async def reject_request(req_id: int):
    pool = await get_pool()
    async with pool.acquire() as conn:
        async with conn.cursor() as cur:
            await cur.execute("SELECT id FROM crew_requests WHERE id=%s", (req_id,))
            if not await cur.fetchone():
                raise HTTPException(status_code=404, detail="request not found")
            await cur.execute("UPDATE crew_requests SET status='denied' WHERE id=%s", (req_id,))
            await cur.execute("INSERT INTO audit_logs (actor, action, details, created_at) VALUES (%s,%s,%s,%s)",
                              ("manager", "reject_request", f"Rejected request {req_id}", datetime.utcnow()))
            await conn.commit()
            return {"ok": True, "id": req_id}

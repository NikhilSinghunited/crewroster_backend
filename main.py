# main.py
from fastapi import FastAPI, HTTPException, Query, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from typing import Optional
import asyncio

import db
import crud
from schemas import CrewCreate, CrewUpdate, FlightCreate, DisruptionCreate, AssignPayload, NotificationCreate

app = FastAPI(title="Roster Admin API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://localhost:5173", "*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.on_event("startup")
async def startup():
    await db.init_db_pool()

@app.on_event("shutdown")
async def shutdown():
    await db.close_db_pool()

# ---------- Crew endpoints ----------
@app.get("/crew")
async def list_crew(search: Optional[str] = Query(None), base: Optional[str] = Query(None), role: Optional[str] = Query(None), page: int = 1, limit: int = 50):
    return {"data": await crud.get_crew_list(search=search, base=base, role=role, page=page, limit=limit)}

@app.get("/crew/{crew_id}")
async def get_crew(crew_id: int):
    row = await crud.get_crew_by_id(crew_id)
    if not row:
        raise HTTPException(status_code=404, detail="Crew not found")
    return row

@app.post("/crew")
async def create_crew(payload: CrewCreate):
    return await crud.create_crew(payload.dict())

@app.patch("/crew/{crew_id}")
async def update_crew(crew_id: int, payload: CrewUpdate):
    updated = await crud.update_crew(crew_id, {k:v for k,v in payload.dict().items() if v is not None})
    if not updated:
        raise HTTPException(status_code=404, detail="Crew not found")
    return updated

@app.post("/crew/{crew_id}/toggle")
async def toggle_crew(crew_id: int):
    row = await crud.toggle_crew_status(crew_id)
    if not row:
        raise HTTPException(status_code=404, detail="Crew not found")
    return row

@app.get("/crew/{crew_id}/rosters")
async def crew_rosters(crew_id: int):
    rows = await crud.fetch_all("SELECT r.*, f.flight_no, f.dep_time, f.arr_time FROM rosters r JOIN flights f ON r.flight_id=f.id WHERE r.crew_id=%s ORDER BY f.dep_time DESC", (crew_id,))
    return {"data": rows}

# ---------- Flights ----------
@app.get("/flights")
async def list_flights(date_from: Optional[str] = None, date_to: Optional[str] = None, page: int = 1, limit: int = 100):
    return {"data": await crud.get_flights(date_from=date_from, date_to=date_to, page=page, limit=limit)}

@app.get("/flights/{flight_id}")
async def get_flight(flight_id: int):
    f = await crud.get_flight_by_id(flight_id)
    if not f:
        raise HTTPException(status_code=404, detail="Flight not found")
    return f

@app.post("/flights")
async def create_flight(payload: FlightCreate):
    return await crud.create_flight(payload.dict())

@app.post("/flights/{flight_id}/cancel")
async def cancel_flight(flight_id: int, background_tasks: BackgroundTasks):
    await db.fetch_one("UPDATE flights SET status='cancelled' WHERE id=%s", (flight_id,))
    await crud.release_rosters_for_flight(flight_id, actor='system_cancel')
    # notify released crew and try auto regenerate / reassign (best-effort)
    rows = await db.fetch_all("SELECT crew_id FROM rosters WHERE flight_id=%s", (flight_id,))
    for r in rows:
        await crud.create_notification(r['crew_id'], f"Flight {flight_id} cancelled. Please check assignments.")
    # background attempt to auto-generate for other flights (policy can be extended)
    background_tasks.add_task(crud.auto_generate_roster_for_flight, flight_id, 'regen_after_cancel')
    return {"status":"cancelled"}

# ---------- Rosters ----------
@app.get("/rosters")
async def list_rosters(search: Optional[str] = None, page: int = 1, limit: int = 100):
    return {"data": await crud.get_rosters(search=search, page=page, limit=limit)}

@app.get("/rosters/flight/{flight_id}")
async def roster_for_flight(flight_id: int):
    return {"data": await crud.get_roster_for_flight(flight_id)}

@app.post("/rosters/assign")
async def assign_roster(payload: AssignPayload):
    await crud.assign_crew_to_flight(payload.flight_id, payload.crew_id, payload.role_on_flight, assigned_by='ui')
    return {"status":"assigned"}

@app.post("/rosters/unassign")
async def unassign_roster(payload: AssignPayload):
    await crud.unassign_crew_from_flight(payload.flight_id, payload.crew_id)
    return {"status":"unassigned"}

# ---------- Approvals ----------
@app.get("/approvals")
async def list_approvals(status: Optional[str] = None, search: Optional[str] = None, page: int = 1, limit: int = 100):
    return {"data": await crud.get_approvals(status=status, search=search, page=page, limit=limit)}

@app.post("/approvals/{request_id}/approve")
async def approve_request(request_id: int):
    updated = await crud.set_approval_status(request_id, "approved", actor='ui_admin')
    return {"data": updated}

@app.post("/approvals/{request_id}/reject")
async def reject_request(request_id: int):
    updated = await crud.set_approval_status(request_id, "denied", actor='ui_admin')
    return {"data": updated}

# ---------- Disruptions ----------
@app.post("/disruptions")
async def create_disruption(payload: DisruptionCreate, background_tasks: BackgroundTasks):
    await crud.create_disruption(payload.flight_id, payload.type, payload.reason, payload.est_resumption)
    background_tasks.add_task(crud.auto_generate_roster_for_flight, payload.flight_id, 'regen_after_disruption')
    return {"status":"recorded"}

# ---------- Notifications ----------
@app.post("/notifications")
async def create_notification(payload: NotificationCreate):
    await crud.create_notification(payload.recipient_crew_id, payload.message)
    return {"status":"ok"}

@app.get("/notifications")
async def get_notifications(crew_id: Optional[int] = None, unread_only: bool = False):
    return {"data": await crud.list_notifications(crew_id, unread_only)}

# ---------- Health ----------
@app.get("/health")
async def health():
    return {"status":"ok"}


@app.get("/flights/{flight_id}/availability")
async def get_flight_availability(flight_id: int):
    """Get detailed availability information for a flight"""
    availability = await crud.check_flight_crew_availability(flight_id)
    if not availability:
        raise HTTPException(status_code=404, detail="Flight not found")
    return availability

# ---------- Roster Generation Endpoints ----------
@app.post("/rosters/generate/{flight_id}")
async def generate_roster_for_flight(flight_id: int, background_tasks: BackgroundTasks):
    """Generate roster for a specific flight"""
    flight = await crud.get_flight_by_id(flight_id)
    if not flight:
        raise HTTPException(status_code=404, detail="Flight not found")
    
    if flight['status'] == 'cancelled':
        raise HTTPException(status_code=400, detail="Cannot generate roster for cancelled flight")
    
    # Generate roster in background
    background_tasks.add_task(crud.auto_generate_roster_for_flight, flight_id, 'manual_generation')
    
    return {"status": "started", "message": f"Roster generation started for flight {flight['flight_no']}"}

@app.post("/rosters/generate/date/{date}")
async def generate_rosters_for_date(date: str, background_tasks: BackgroundTasks):
    """Generate rosters for all flights on a specific date"""
    flights = await crud.fetch_all("SELECT id FROM flights WHERE flight_date = %s AND status = 'scheduled'", (date,))
    
    if not flights:
        raise HTTPException(status_code=404, detail="No scheduled flights found for this date")
    
    for flight in flights:
        background_tasks.add_task(crud.auto_generate_roster_for_flight, flight['id'], 'batch_generation')
    
    return {"status": "started", "message": f"Roster generation started for {len(flights)} flights on {date}"}

@app.get("/rosters/generate/status/{flight_id}")
async def get_generation_status(flight_id: int):
    """Get the status of roster generation for a flight"""
    # Check recent audit logs for generation status
    status_log = await crud.fetch_one("""
        SELECT action, details, created_at 
        FROM audit_logs 
        WHERE details LIKE %s 
        ORDER BY created_at DESC 
        LIMIT 1
    """, (f'%"flight_id":{flight_id}%',))
    
    if not status_log:
        return {"status": "not_started", "message": "No generation activity found"}
    
    if status_log['action'] == 'auto_generate_roster':
        return {"status": "completed", "message": "Roster generation completed", "timestamp": status_log['created_at']}
    elif status_log['action'] == 'auto_generate_error':
        return {"status": "error", "message": "Roster generation failed", "error": status_log['details'], "timestamp": status_log['created_at']}
    elif status_log['action'] == 'incomplete_roster':
        return {"status": "partial", "message": "Roster partially generated", "details": status_log['details'], "timestamp": status_log['created_at']}
    
    return {"status": "unknown", "message": "Unknown generation status"}

@app.get("/airport/{airport_code}/crew/availability/{date}")
async def get_airport_crew_availability(airport_code: str, date: str):
    """Get available crew at a specific airport on a date"""
    try:
        # Get crew based at this airport - ensure it returns a list
        based_crew = await crud.fetch_all("""
            SELECT * FROM crew_members 
            WHERE base_airport = %s AND status = 'active'
        """, (airport_code,))
        
        # Get crew who will be at this airport (arriving or transiting)
        arriving_crew = await crud.fetch_all("""
            SELECT DISTINCT cm.* 
            FROM crew_members cm
            JOIN rosters r ON cm.id = r.crew_id
            JOIN flights f ON r.flight_id = f.id
            WHERE f.arr_airport = %s 
            AND DATE(f.arr_time) = %s
            AND r.status = 'assigned'
        """, (airport_code, date))
        
        # Convert to lists if they are tuples
        based_crew_list = list(based_crew) if isinstance(based_crew, tuple) else based_crew
        arriving_crew_list = list(arriving_crew) if isinstance(arriving_crew, tuple) else arriving_crew
        
        available_crew = []
        
        # Combine both lists safely
        all_crew = based_crew_list + arriving_crew_list
        
        for crew in all_crew:
            # Check if crew is available at this airport
            is_available = await crud.is_crew_available_at_airport(crew['id'], airport_code, date)
            if is_available:
                crew_info = {
                    "crew_id": crew['id'],
                    "crew_code": crew['crew_code'],
                    "full_name": crew['full_name'],
                    "role": crew['role'],
                    "rank": crew['rank'],
                    "base_airport": crew['base_airport'],
                    "available_at_airport": True,
                    "availability_details": await crud.get_crew_availability_details(crew['id'], date)
                }
                available_crew.append(crew_info)
        
        return {
            "airport": airport_code,
            "date": date,
            "based_crew_count": len(based_crew_list),
            "arriving_crew_count": len(arriving_crew_list),
            "available_crew_count": len(available_crew),
            "available_crew": available_crew
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error fetching airport availability: {str(e)}")
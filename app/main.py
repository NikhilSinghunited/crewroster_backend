# app/main.py
from fastapi import FastAPI
import uvicorn
from app.db import create_pool, close_pool
from app.routes import crew, approvals, rosters, absences, flights

app = FastAPI(title="Crew Rostering API")

app.include_router(crew.router, prefix="/crew", tags=["crew"])
app.include_router(approvals.router)  # /crew_requests
app.include_router(rosters.router, prefix="/rosters", tags=["rosters"])
app.include_router(absences.router, prefix="/absences", tags=["absences"])
app.include_router(flights.router, prefix="/flights", tags=["flights"])
@app.get("/flights/{flight_id}/availability")
async def get_flight_availability(flight_id: int):
    """Get detailed availability information for a flight"""
    availability = await crud.check_flight_crew_availability(flight_id)
    if not availability:
        raise HTTPException(status_code=404, detail="Flight not found")
    return availability
@app.on_event("startup")
async def startup():
    await create_pool()
    print("DB pool created")

@app.on_event("shutdown")
async def shutdown():
    await close_pool()
    print("DB pool closed")

if __name__ == "__main__":
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)

# schemas.py
from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime, date

class CrewBase(BaseModel):
    crew_code: str
    full_name: str
    role: str
    rank: Optional[str] = None
    base_airport: Optional[str] = None
    qualifications: Optional[str] = None

class CrewCreate(CrewBase):
    phone: Optional[str] = None
    email: Optional[str] = None
    passport_no: Optional[str] = None
    medical_valid_until: Optional[date] = None

class CrewUpdate(BaseModel):
    full_name: Optional[str]
    rank: Optional[str]
    base_airport: Optional[str]
    qualifications: Optional[str]
    phone: Optional[str]
    email: Optional[str]
    passport_no: Optional[str]
    medical_valid_until: Optional[date]
    status: Optional[str]

class FlightCreate(BaseModel):
    flight_no: str
    flight_date: date
    dep_airport: str
    arr_airport: str
    dep_time: datetime
    arr_time: datetime
    aircraft_type: str
    seats: int
    required_pilots: int = 2
    required_cabin: int = 0
    status: Optional[str] = "scheduled"

class DisruptionCreate(BaseModel):
    flight_id: int
    type: str
    reason: Optional[str] = None
    est_resumption: Optional[datetime] = None

class ApproveRejectRes(BaseModel):
    id: int
    status: str

class AssignPayload(BaseModel):
    flight_id: int
    crew_id: int
    role_on_flight: Optional[str] = None

class NotificationCreate(BaseModel):
    recipient_crew_id: Optional[int]
    message: str

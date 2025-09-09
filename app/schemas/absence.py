# app/schemas/absence.py
from pydantic import BaseModel
from typing import Optional

class AbsenceRequest(BaseModel):
    crew_id: int
    start_date: str  # YYYY-MM-DD
    end_date: str    # YYYY-MM-DD
    reason: Optional[str] = "unspecified"

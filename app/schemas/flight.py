# app/schemas/flight.py
from pydantic import BaseModel

class DelayRequest(BaseModel):
    minutes: int

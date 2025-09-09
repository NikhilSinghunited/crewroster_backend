# scripts/cancel_flight.py
import asyncio
from app.services.roster import cancel_flight

async def main():
    flight_id = int(input("Enter flight_id to cancel: "))
    await cancel_flight(flight_id)

if __name__ == "__main__":
    asyncio.run(main())

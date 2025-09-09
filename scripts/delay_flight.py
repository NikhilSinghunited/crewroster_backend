# scripts/delay_flight.py
import asyncio
from app.services.roster import delay_flight

async def main():
    flight_id = int(input("Enter flight_id to delay: "))
    delay_minutes = int(input("Enter delay minutes: "))
    await delay_flight(flight_id, delay_minutes)

if __name__ == "__main__":
    asyncio.run(main())

# scripts/check_db.py
import asyncio
import aiomysql
from app.db import create_pool, close_pool, get_pool
import os

async def main():
    print("ENV DB_DATABASE =", os.getenv("DB_DATABASE"))
    pool = await create_pool()
    async with pool.acquire() as conn:
        async with conn.cursor() as cur:
            await cur.execute("SELECT DATABASE()")
            db = await cur.fetchone()
            print("Connected database (SELECT DATABASE()):", db[0] if db else None)
            await cur.execute("SHOW TABLES LIKE 'crew_members'")
            r = await cur.fetchone()
            print("crew_members exists:", bool(r))
    await close_pool()

if __name__ == "__main__":
    asyncio.run(main())

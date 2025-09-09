# db.py
import os
import asyncio
import ssl
import aiomysql
from dotenv import load_dotenv
from typing import Optional

load_dotenv()

DB_HOST = os.getenv("DB_HOST", "localhost")
DB_PORT = int(os.getenv("DB_PORT", "4000"))
DB_USER = os.getenv("DB_USERNAME", "root")
DB_PASS = os.getenv("DB_PASSWORD", "")
DB_NAME = os.getenv("DB_DATABASE", None)  # optional; SQL file contains CREATE/USE
DB_SSL_CA = os.getenv("DB_SSL_CA")

pool: Optional[aiomysql.Pool] = None

async def init_db_pool(loop=None):
    global pool
    if loop is None:
        loop = asyncio.get_event_loop()

    ssl_params = None
    if DB_SSL_CA:
        ssl_ctx = ssl.create_default_context(cafile=DB_SSL_CA)
        ssl_params = ssl_ctx

    pool = await aiomysql.create_pool(
        host=DB_HOST,
        port=DB_PORT,
        user=DB_USER,
        password=DB_PASS,
        db=DB_NAME,
        minsize=1,
        maxsize=10,
        autocommit=True,
        loop=loop,
        charset="utf8mb4",
        ssl=ssl_params,
    )
    return pool

async def close_db_pool():
    global pool
    if pool:
        pool.close()
        await pool.wait_closed()
        pool = None

async def fetch_all(query: str, params: tuple = ()):
    async with pool.acquire() as conn:
        async with conn.cursor(aiomysql.DictCursor) as cur:
            await cur.execute(query, params)
            return await cur.fetchall()

async def fetch_one(query: str, params: tuple = ()):
    async with pool.acquire() as conn:
        async with conn.cursor(aiomysql.DictCursor) as cur:
            await cur.execute(query, params)
            return await cur.fetchone()

async def execute(query: str, params: tuple = ()):
    async with pool.acquire() as conn:
        async with conn.cursor() as cur:
            await cur.execute(query, params)
            return cur.lastrowid

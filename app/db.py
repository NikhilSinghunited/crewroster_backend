# app/db.py
import os
import ssl
from dotenv import load_dotenv
import aiomysql
from typing import Optional

load_dotenv()

DB_HOST = os.getenv("DB_HOST", "localhost")
DB_PORT = int(os.getenv("DB_PORT", "4000"))
DB_USER = os.getenv("DB_USERNAME", "root")
DB_PASS = os.getenv("DB_PASSWORD", "")
DB_NAME = os.getenv("DB_DATABASE", "roster_db")
DB_SSL_CA = os.getenv("DB_SSL_CA") or None

_pool: Optional[aiomysql.Pool] = None

def _build_ssl_context() -> Optional[ssl.SSLContext]:
    if not DB_SSL_CA:
        return None
    ctx = ssl.create_default_context(cafile=DB_SSL_CA)
    return ctx

async def create_pool():
    global _pool
    if _pool is not None:
        return _pool
    ssl_ctx = _build_ssl_context()
    _pool = await aiomysql.create_pool(
        host=DB_HOST,
        port=DB_PORT,
        user=DB_USER,
        password=DB_PASS,
        db=DB_NAME,
        ssl=ssl_ctx,
        autocommit=False,
        minsize=1,
        maxsize=10,
    )
    return _pool

async def get_pool():
    global _pool
    if _pool is None:
        return await create_pool()
    return _pool

async def close_pool():
    global _pool
    if _pool:
        _pool.close()
        await _pool.wait_closed()
        _pool = None

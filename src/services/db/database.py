from asyncpg import Connection, Pool, create_pool
from dotenv import load_dotenv
import time
import os


pool: Pool = None


async def connect():
    global pool
    
    load_dotenv()
    
    print("[DB] [INFO]", "[INICIANDO CONEXÃO]")
    
    try:
        pool = await create_pool(
            dsn=os.getenv("DB_URL"),
            min_size=2,
            max_size=20,
            command_timeout=60,
            statement_cache_size=0,
            timeout=30,
            max_inactive_connection_lifetime=300
        )                    

        print("[DB] [INFO]", "[CONEXÃO ABERTA]")
        
    except Exception as e:
        print("[DB] [ERROR]", f"[FALHA AO CONECTAR: {e}]")
        raise
    
    
async def disconnect():
    if pool:
        await pool.close()
        print("[DB] [INFO] Conexões encerradas.")


async def get_conn():
    if not pool:
        raise RuntimeError("Database pool not initialized")
    
    async with pool.acquire() as conn:
        yield conn
                

async def version(conn: Connection) -> str:
    return await conn.fetchval("SELECT version()")


async def health(conn: Connection) -> bool:
    try:
        await conn.fetchval("SELECT 1")
        return True
    except Exception:
        return False


async def ping(conn: Connection) -> float:
    start = time.perf_counter()
    await conn.fetchval("SELECT 1")
    return (time.perf_counter() - start) * 1000
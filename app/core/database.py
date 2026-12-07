
import asyncpg

from fastapi import Request

from app.core.config import settings


# Create database connection pool
async def create_db_pool():
    return await asyncpg.create_pool(
        dsn=settings.database_url,
        min_size=1,
        max_size=5
    )


# Provide database connection
async def get_db_connection(request: Request):
    pool = request.app.state.pool

    async with pool.acquire() as connection:
        yield connection

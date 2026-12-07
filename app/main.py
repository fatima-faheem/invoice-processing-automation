from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.routes import router
from app.api.invoices import router as invoices_router
from app.core.database import create_db_pool


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.pool = await create_db_pool()

    yield

    await app.state.pool.close()


app = FastAPI(
    title="Invoice Processing Automation",
    description="An AI-powered invoice processing system",
    version="0.1.0",
    lifespan=lifespan
)

app.include_router(router)
app.include_router(invoices_router)
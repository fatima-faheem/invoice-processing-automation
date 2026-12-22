
from contextlib import asynccontextmanager

from fastapi import FastAPI
from google import genai

from app.api.routes import router
from app.api.invoices_router import router as invoices_router
from app.core.config import settings
from app.core.database import create_db_pool


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.pool = await create_db_pool()

    gemini_base_client = None

    if settings.gemini_api_key:
        gemini_base_client = genai.Client(
            api_key=settings.gemini_api_key
        )

        app.state.gemini_client = gemini_base_client.aio
    else:
        app.state.gemini_client = None

    try:
        yield

    finally:
        if gemini_base_client:
            await app.state.gemini_client.aclose()
            gemini_base_client.close()

        await app.state.pool.close()


app = FastAPI(
    title="Invoice Processing Automation",
    description="An AI-powered invoice processing system",
    version="0.1.0",
    lifespan=lifespan
)

app.include_router(router)
app.include_router(invoices_router)

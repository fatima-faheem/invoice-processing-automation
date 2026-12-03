from fastapi import FastAPI
from app.api.routes import router
from app.api.invoices import router as invoices_router

app = FastAPI(
    title="Invoice Processing Automation",
    description="An AI-powered invoice processing system",
    version="0.1.0"
)
app.include_router(invoices_router)
app.include_router(router)

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.auth.firebase import init_firebase
from app.config import settings
from app.db.seed import seed_simulated_datacenter
from app.routers import analysis, dashboard, datacenter, health, rag


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_firebase()
    seed_simulated_datacenter()
    yield


app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health.router)
app.include_router(dashboard.router)
app.include_router(datacenter.router)
app.include_router(rag.router)
app.include_router(analysis.router)

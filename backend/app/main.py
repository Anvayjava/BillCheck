from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.ballot import router as ballot_router
from app.api.bills import router as bills_router
from app.api.districts import router as districts_router
from app.api.facilities import router as facilities_router
from app.api.follow_money import router as follow_money_router
from app.api.races import router as races_router
from app.api.representatives import router as representatives_router
from app.api.user_profiles import router as profiles_router
from app.core.config import get_settings
from app.core.database import init_db


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(title="Legislation Impact API", lifespan=lifespan)

settings = get_settings()
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(bills_router)
app.include_router(profiles_router)
app.include_router(districts_router)
app.include_router(facilities_router)
app.include_router(ballot_router)
app.include_router(races_router)
app.include_router(follow_money_router)
app.include_router(representatives_router)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}

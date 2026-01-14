from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from config import settings  # noqa: F401
from routers.weather import router as weather_router
from routers.auth import router as auth_router
from services.scheduler import start_scheduler, stop_scheduler
from services.calibration import load_models
from routers.scheduler import router as scheduler_router
from routers.settings import router as settings_router

from contextlib import asynccontextmanager

@asynccontextmanager
async def lifespan(app: FastAPI):
    load_models()
    yield


app = FastAPI(title="Weather Ensemble Prototype", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(weather_router)
app.include_router(auth_router)


@app.on_event("startup")
async def _startup():
    load_models()
    await start_scheduler()


@app.on_event("shutdown")
async def _shutdown():
    await stop_scheduler()

app.include_router(scheduler_router)
app.include_router(settings_router)
from routers.notifications import router as notifications_router
app.include_router(notifications_router)

for r in app.router.routes:
    if getattr(r, "methods", None) and getattr(r, "path", None):
        if "settings" in r.path:
            print("ROUTE:", r.methods, r.path)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
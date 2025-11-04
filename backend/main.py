from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from config import settings  # noqa: F401
from routers.weather import router as weather_router


app = FastAPI(title="Weather Ensemble Prototype")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(weather_router)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)



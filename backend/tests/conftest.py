import pytest
import pytest_asyncio
from fastapi import FastAPI
from httpx import AsyncClient

from routers.weather import router as weather_router
from services.auth import get_current_user_optional


@pytest.fixture
def app() -> FastAPI:
    app = FastAPI()
    app.include_router(weather_router)

    # Default: anonymous user for all tests (prevents DB calls via auth)
    async def _anon_user():
        return None

    app.dependency_overrides[get_current_user_optional] = _anon_user
    return app


@pytest_asyncio.fixture
async def client(app: FastAPI):
    async with AsyncClient(app=app, base_url="http://test") as ac:
        yield ac
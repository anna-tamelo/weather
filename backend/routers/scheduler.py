import logging
from fastapi import APIRouter

from services.scheduler import _run_once

router = APIRouter(prefix="/scheduler", tags=["scheduler"])
logger = logging.getLogger("scheduler")


@router.post("/run")
async def run_once():
    logger.info("Manual scheduler run triggered via API")
    await _run_once()
    return {"status": "ok"}
import os
import httpx
import json
import logging

logger = logging.getLogger("supabase_service")
logger.setLevel(logging.INFO)

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_SERVICE_KEY")

if not SUPABASE_URL or not SUPABASE_KEY:
    logger.error("Supabase credentials missing: check SUPABASE_URL and SUPABASE_SERVICE_KEY env vars")


async def save_forecast(lat: float, lon: float, days: int, result):
    if not SUPABASE_URL or not SUPABASE_KEY:
        logger.error("Skipping save: Supabase config missing.")
        return

    url = f"{SUPABASE_URL}/rest/v1/forecast_history"
    headers = {
        "apikey": SUPABASE_KEY,
        "Authorization": f"Bearer {SUPABASE_KEY}",
        "Content-Type": "application/json",
        "Prefer": "return=minimal",
    }

    payload = {
        "lat": lat,
        "lon": lon,
        "days": days,
        "raw_response": json.loads(result.json()),
    }

    try:
        async with httpx.AsyncClient(timeout=10) as client:
            response = await client.post(url, headers=headers, json=payload)

        if response.status_code not in (200, 201, 204):
            logger.error(f"Supabase insert failed ({response.status_code}): {response.text}")
        else:
            logger.info(f"Forecast saved to Supabase lat={lat}, lon={lon}, days={days}")

    except Exception as exc:
        logger.exception(f"Error saving forecast to Supabase: {exc}")


async def get_forecast_history(lat: float, lon: float):
    if not SUPABASE_URL or not SUPABASE_KEY:
        logger.error("Supabase config missing.")
        return []

    url = f"{SUPABASE_URL}/rest/v1/forecast_history"
    headers = {
        "apikey": SUPABASE_KEY,
        "Authorization": f"Bearer {SUPABASE_KEY}",
        "Content-Type": "application/json",
    }
    params = {
        "lat": f"eq.{lat}",
        "lon": f"eq.{lon}",
        "order": "timestamp.desc",
    }

    try:
        async with httpx.AsyncClient(timeout=10) as client:
            response = await client.get(url, headers=headers, params=params)

        if response.status_code != 200:
            logger.error(f"Supabase fetch failed ({response.status_code}): {response.text}")
            return []

        data = response.json()
        logger.info(f"Loaded {len(data)} historical forecast entries from Supabase lat={lat}, lon={lon}")
        return data

    except Exception as exc:
        logger.exception(f"Error fetching forecast history: {exc}")
        return []

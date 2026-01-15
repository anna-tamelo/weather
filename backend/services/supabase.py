import os
import httpx
import json
import logging
from typing import Any, Dict, Optional, List

logger = logging.getLogger("supabase_service")
logger.setLevel(logging.INFO)

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_SERVICE_KEY")

if not SUPABASE_URL or not SUPABASE_KEY:
    logger.error("Supabase credentials missing: check SUPABASE_URL and SUPABASE_SERVICE_KEY env vars")


def _base_headers(prefer_return: Optional[str] = None) -> Dict[str, str]:
    headers = {
        "apikey": SUPABASE_KEY or "",
        "Authorization": f"Bearer {SUPABASE_KEY}" if SUPABASE_KEY else "",
        "Content-Type": "application/json",
    }
    if prefer_return:
        headers["Prefer"] = f"return={prefer_return}"
    return headers


async def _request(
    method: str,
    table: str,
    *,
    params: Optional[Dict[str, str]] = None,
    json_body: Optional[Dict[str, Any]] = None,
    prefer_return: Optional[str] = None,
    timeout: float = 10.0,
) -> httpx.Response:
    if not SUPABASE_URL or not SUPABASE_KEY:
        raise RuntimeError("Supabase config missing (SUPABASE_URL / SUPABASE_SERVICE_KEY).")

    url = f"{SUPABASE_URL}/rest/v1/{table}"
    headers = _base_headers(prefer_return=prefer_return)

    async with httpx.AsyncClient(timeout=timeout) as client:
        resp = await client.request(method, url, headers=headers, params=params, json=json_body)
    return resp


def _model_to_json(result: Any) -> Any:
    try:
        if hasattr(result, "model_dump"):
            return result.model_dump()
        if hasattr(result, "dict"):
            return result.dict()
        if hasattr(result, "json"):
            return json.loads(result.json())
        return result
    except Exception:
        try:
            return json.loads(result.json())
        except Exception:
            return result

async def save_forecast(lat: float, lon: float, days: int, result: Any, user_id: Optional[str] = None) -> None:
    if not SUPABASE_URL or not SUPABASE_KEY:
        logger.error("Skipping save: Supabase config missing.")
        return

    payload: Dict[str, Any] = {
        "lat": lat,
        "lon": lon,
        "days": days,
        "raw_response": _model_to_json(result),
    }
    if user_id:
        payload["user_id"] = user_id

    try:
        resp = await _request("POST", "forecast_history", json_body=payload, prefer_return="minimal")
        if resp.status_code not in (200, 201, 204):
            logger.error(f"Supabase insert failed ({resp.status_code}): {resp.text}")
        else:
            logger.info(f"Forecast saved to Supabase lat={lat}, lon={lon}, days={days}, user_id={user_id or 'NULL'}")
    except Exception as exc:
        logger.exception(f"Error saving forecast to Supabase: {exc}")


async def get_forecast_history(lat: float, lon: float, user_id: Optional[str] = None) -> List[Dict[str, Any]]:
    if not SUPABASE_URL or not SUPABASE_KEY:
        logger.error("Supabase config missing.")
        return []

    params: Dict[str, str] = {
        "lat": f"eq.{lat}",
        "lon": f"eq.{lon}",
        "order": "timestamp.desc",
    }
    if user_id:
        params["user_id"] = f"eq.{user_id}"

    try:
        resp = await _request("GET", "forecast_history", params=params)
        if resp.status_code != 200:
            logger.error(f"Supabase fetch failed ({resp.status_code}): {resp.text}")
            return []
        data = resp.json()
        logger.info(
            f"Loaded {len(data)} history entries lat={lat}, lon={lon}, user_id={user_id or 'ANY'}"
        )
        return data
    except Exception as exc:
        logger.exception(f"Error fetching forecast history: {exc}")
        return []

async def get_user_by_login(login: str) -> Optional[Dict[str, Any]]:
    if not SUPABASE_URL or not SUPABASE_KEY:
        logger.error("Supabase config missing.")
        return None

    params = {"login": f"eq.{login}", "select": "*", "limit": "1"}
    try:
        resp = await _request("GET", "app_users", params=params)
        if resp.status_code != 200:
            logger.error(f"Supabase get_user_by_login failed ({resp.status_code}): {resp.text}")
            return None
        rows = resp.json()
        return rows[0] if rows else None
    except Exception as exc:
        logger.exception(f"Error in get_user_by_login: {exc}")
        return None


async def get_user_by_email(email: str) -> Optional[Dict[str, Any]]:
    if not SUPABASE_URL or not SUPABASE_KEY:
        logger.error("Supabase config missing.")
        return None

    params = {"email": f"eq.{email}", "select": "*", "limit": "1"}
    try:
        resp = await _request("GET", "app_users", params=params)
        if resp.status_code != 200:
            logger.error(f"Supabase get_user_by_email failed ({resp.status_code}): {resp.text}")
            return None
        rows = resp.json()
        return rows[0] if rows else None
    except Exception as exc:
        logger.exception(f"Error in get_user_by_email: {exc}")
        return None


async def get_user_by_id(user_id: str) -> Optional[Dict[str, Any]]:
    if not SUPABASE_URL or not SUPABASE_KEY:
        logger.error("Supabase config missing.")
        return None

    params = {"id": f"eq.{user_id}", "select": "*", "limit": "1"}
    try:
        resp = await _request("GET", "app_users", params=params)
        if resp.status_code != 200:
            logger.error(f"Supabase get_user_by_id failed ({resp.status_code}): {resp.text}")
            return None
        rows = resp.json()
        return rows[0] if rows else None
    except Exception as exc:
        logger.exception(f"Error in get_user_by_id: {exc}")
        return None


async def create_user(login: str, email: str, name: Optional[str], password_hash: str) -> Optional[Dict[str, Any]]:
    if not SUPABASE_URL or not SUPABASE_KEY:
        logger.error("Supabase config missing.")
        return None

    payload: Dict[str, Any] = {
        "login": login,
        "email": email,
        "password_hash": password_hash,
    }
    if name is not None:
        payload["name"] = name

    try:
        resp = await _request("POST", "app_users", json_body=payload, prefer_return="representation")
        if resp.status_code not in (200, 201):
            logger.error(f"Supabase create_user failed ({resp.status_code}): {resp.text}")
            return None
        rows = resp.json()
        return rows[0] if rows else None
    except Exception as exc:
        logger.exception(f"Error in create_user: {exc}")
        return None


async def update_user(user_id: str, payload: Dict[str, Any]) -> bool:
    if not SUPABASE_URL or not SUPABASE_KEY:
        logger.error("Supabase config missing.")
        return False

    params = {"id": f"eq.{user_id}"}
    try:
        resp = await _request("PATCH", "app_users", params=params, json_body=payload, prefer_return="minimal")
        if resp.status_code not in (200, 204):
            logger.error(f"Supabase update_user failed ({resp.status_code}): {resp.text}")
            return False
        return True
    except Exception as exc:
        logger.exception(f"Error in update_user: {exc}")
        return False
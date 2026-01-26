from __future__ import annotations

import datetime as dt
from pathlib import Path
from typing import Dict, List, Optional

import joblib
import pandas as pd

from schemas.weather import DailyForecast

_MODEL_TMIN = None
_MODEL_TMAX = None
_MODEL_PREC = None


def _default_models_dir() -> Path:
	return Path(__file__).resolve().parents[2] / "ml" / "models"


def load_models(models_dir: Optional[str] = None) -> bool:
	"""
	Load trained models from joblib files. Returns True if all loaded, else False.
	"""
	global _MODEL_TMIN, _MODEL_TMAX, _MODEL_PREC

	base = Path(models_dir) if models_dir else _default_models_dir()
	tmin_path = base / "rf_act_tmin.joblib"
	tmax_path = base / "rf_act_tmax.joblib"
	prec_path = base / "rf_act_prec.joblib"

	try:
		_MODEL_TMIN = joblib.load(tmin_path)
		_MODEL_TMAX = joblib.load(tmax_path)
		_MODEL_PREC = joblib.load(prec_path)
		return True
	except Exception as exc:  # noqa: BLE001
		# Leave models as None if failed
		print(f"[calibration] Model load failed from {base}: {exc}")
		_MODEL_TMIN = _MODEL_TMAX = _MODEL_PREC = None
		return False


def _find_source_daily(sources: List[Dict], name: str) -> Dict[str, Dict]:
	for s in sources:
		if s.get("source") == name:
			return {d["date"]: d for d in (s.get("daily") or [])}
	return {}


def _build_feature_rows(lat: float, lon: float, ensemble: List[DailyForecast], sources: List[Dict]) -> pd.DataFrame:
	src_om = _find_source_daily(sources, "openmeteo")
	src_wa = _find_source_daily(sources, "weatherapi")
	src_metno = _find_source_daily(sources, "metno")
	src_7timer = _find_source_daily(sources, "7timer")

	rows: List[Dict] = []
	for d in ensemble:
		date = d.date
		try:
			dtobj = dt.date.fromisoformat(date)
		except Exception:
			continue

		row: Dict = {
			"lat": float(lat),
			"lon": float(lon),
			"doy": dtobj.timetuple().tm_yday,
			"month": dtobj.month,
			"fc_ens_tmin": float(d.temp_min),
			"fc_ens_tmax": float(d.temp_max),
			"fc_ens_prec": float(d.precipitation_sum),
		}
		# Fill per-source features, fallback to ensemble if missing
		for name, src in [("openmeteo", src_om), ("weatherapi", src_wa), ("metno", src_metno), ("7timer", src_7timer)]:
			x = src.get(date)
			row[f"fc_{name}_tmin"] = float(x["temp_min"]) if x else row["fc_ens_tmin"]
			row[f"fc_{name}_tmax"] = float(x["temp_max"]) if x else row["fc_ens_tmax"]
			row[f"fc_{name}_prec"] = float(x["precipitation_sum"]) if x else row["fc_ens_prec"]
		rows.append(row)

	return pd.DataFrame(rows)


def calibrate_forecast(forecast_payload: Dict) -> List[Dict]:
	"""
	Accepts the JSON payload of EnsembleForecast (dict) and returns list of
	{ date, tmin_calibrated, tmax_calibrated, prec_calibrated }.
	"""
	if _MODEL_TMIN is None or _MODEL_TMAX is None or _MODEL_PREC is None:
		raise RuntimeError("Calibration models not loaded. Call load_models() on startup.")

	lat = float(forecast_payload.get("lat"))
	lon = float(forecast_payload.get("lon"))

	ensemble_raw = forecast_payload.get("ensemble") or []
	# Convert to DailyForecast pydantic-compatible objects
	ensemble: List[DailyForecast] = []
	for d in ensemble_raw:
		try:
			ensemble.append(
				DailyForecast(
					date=d["date"],
					temp_min=float(d["temp_min"]),
					temp_max=float(d["temp_max"]),
					precipitation_sum=float(d["precipitation_sum"]),
				)
			)
		except Exception:
			continue

	features = _build_feature_rows(lat, lon, ensemble, forecast_payload.get("sources") or [])
	if features.empty:
		return []

	tmin = _MODEL_TMIN.predict(features)
	tmax = _MODEL_TMAX.predict(features)
	prec = _MODEL_PREC.predict(features)

	out: List[Dict] = []
	for i, d in enumerate(ensemble):
		out.append(
			{
				"date": d.date,
				"tmin_calibrated": float(tmin[i]),
				"tmax_calibrated": float(tmax[i]),
				"prec_calibrated": float(prec[i]),
			}
		)
	return out



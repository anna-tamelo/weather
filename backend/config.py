from dotenv import load_dotenv
from pydantic import BaseSettings
import os

load_dotenv()


class Settings(BaseSettings):
    WEATHERAPI_FORECAST_URL: str = "https://api.weatherapi.com/v1/forecast.json"
    OPENMETEO_FORECAST_URL: str = "https://api.open-meteo.com/v1/forecast"
    OPENMETEO_HISTORY_URL: str = "https://archive-api.open-meteo.com/v1/archive"
    METNO_FORECAST_URL: str = "https://api.met.no/weatherapi/locationforecast/2.0/compact"
    SEVENTIMER_FORECAST_URL: str = "https://www.7timer.info/bin/api.pl"

    SUPABASE_URL = os.getenv("SUPABASE_URL")
    SUPABASE_SERVICE_KEY = os.getenv("SUPABASE_SERVICE_KEY")


    SCHEDULE_ENABLED: bool = True
    SCHEDULE_INTERVAL_HOURS: int = 2
    FORECAST_DAYS: int = 3
    LOCATIONS_CSV: str = ""
    NOTIFICATIONS_ENABLED: bool = True

    class Config:
        env_file = ".env"
        case_sensitive = False

settings = Settings()
from dotenv import load_dotenv
from pydantic import BaseSettings

load_dotenv()


class Settings(BaseSettings):
    class Config:
        env_file = ".env"
        case_sensitive = False

settings = Settings()


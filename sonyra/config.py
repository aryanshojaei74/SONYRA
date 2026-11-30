import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()


def _admins() -> tuple:
    raw = os.getenv("ADMIN_IDS", "")
    return tuple(int(x) for x in raw.replace(" ", "").split(",") if x.strip())


@dataclass(frozen=True)
class Settings:
    bot_token: str = os.getenv("BOT_TOKEN", "")
    admin_ids: tuple = _admins()
    webapp_url: str = os.getenv("WEBAPP_URL", "").rstrip("/")
    port: int = int(os.getenv("PORT", "8080"))
    db_path: str = os.getenv("DB_PATH", str(Path("data/sonyra.db")))
    jamendo_client_id: str = os.getenv("JAMENDO_CLIENT_ID", "")


settings = Settings()

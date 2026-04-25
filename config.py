from dataclasses import dataclass
import os

from dotenv import load_dotenv


load_dotenv()


@dataclass(slots=True)
class Config:
    bot_token: str
    admin_id: int
    database_url: str
    log_file: str = ""


def load_config() -> Config:
    bot_token = os.getenv("BOT_TOKEN", "").strip()
    admin_raw = os.getenv("ADMIN_ID", "").strip()
    database_url = os.getenv("DATABASE_URL", "").strip()
    log_file = os.getenv("LOG_FILE", "").strip()

    if not bot_token:
        raise ValueError("BOT_TOKEN is not set in environment variables.")
    if not admin_raw:
        raise ValueError("ADMIN_ID is not set in environment variables.")
    if not admin_raw.isdigit():
        raise ValueError("ADMIN_ID must be numeric.")
    if not database_url:
        raise ValueError("DATABASE_URL is not set in environment variables.")

    return Config(
        bot_token=bot_token,
        admin_id=int(admin_raw),
        database_url=database_url,
        log_file=log_file,
    )

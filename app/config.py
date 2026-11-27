"""Загрузка настроек из .env."""

from __future__ import annotations

import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()

REQUIRED = ("BOT_TOKEN", "OPENAI_API_KEY", "SUPABASE_URL", "SUPABASE_SERVICE_KEY")


@dataclass(frozen=True)
class Config:
    bot_token: str
    openai_api_key: str
    openai_model: str
    supabase_url: str
    supabase_service_key: str
    dispatcher_chat_id: int | None


def load_config() -> Config:
    missing = [name for name in REQUIRED if not os.getenv(name)]
    if missing:
        raise SystemExit(
            "Заполните переменные в .env (см. .env.example): " + ", ".join(missing)
        )
    raw_chat_id = os.getenv("DISPATCHER_CHAT_ID", "").strip()
    return Config(
        bot_token=os.environ["BOT_TOKEN"],
        openai_api_key=os.environ["OPENAI_API_KEY"],
        openai_model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
        supabase_url=os.environ["SUPABASE_URL"].rstrip("/"),
        supabase_service_key=os.environ["SUPABASE_SERVICE_KEY"],
        dispatcher_chat_id=int(raw_chat_id) if raw_chat_id else None,
    )

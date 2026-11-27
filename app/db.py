"""Supabase: таблицы drivers/requests и Storage для фото."""

from __future__ import annotations

import logging

from postgrest.exceptions import APIError

try:  # supabase-py менял имя фабрики асинхронного клиента между версиями
    from supabase import create_async_client
except ImportError:  # pragma: no cover
    from supabase import acreate_client as create_async_client

logger = logging.getLogger(__name__)

PHOTO_BUCKET = "breakdown-photos"


class Database:
    def __init__(self, client, base_url: str) -> None:
        self._client = client
        self._base_url = base_url.rstrip("/")

    @classmethod
    async def connect(cls, url: str, service_key: str) -> "Database":
        return cls(await create_async_client(url, service_key), url)

    async def ensure_bucket(self) -> None:
        try:
            await self._client.storage.create_bucket(PHOTO_BUCKET, options={"public": True})
            logger.info("Создан bucket %s", PHOTO_BUCKET)
        except Exception:
            pass  # bucket уже существует

    # --- водители ---

    async def get_driver(self, tg_id: int) -> dict | None:
        result = (
            await self._client.table("drivers").select("*").eq("tg_id", tg_id).limit(1).execute()
        )
        return result.data[0] if result.data else None

    async def save_driver(self, tg_id: int, name: str, phone: str, plate: str) -> None:
        await self._client.table("drivers").upsert(
            {"tg_id": tg_id, "name": name, "phone": phone, "plate": plate}
        ).execute()

    # --- заявки ---

    async def request_exists(self, driver_tg_id: int, source_message_id: int) -> bool:
        result = (
            await self._client.table("requests")
            .select("id")
            .eq("driver_tg_id", driver_tg_id)
            .eq("source_message_id", source_message_id)
            .limit(1)
            .execute()
        )
        return bool(result.data)

    async def create_request(self, **fields) -> dict | None:
        """None — заявка из этого исходного сообщения уже есть (дедупликация)."""
        try:
            result = await self._client.table("requests").insert(fields).execute()
        except APIError as error:
            if error.code == "23505":  # нарушение unique(driver_tg_id, source_message_id)
                return None
            raise
        return result.data[0]

    async def get_request(self, request_id: int) -> dict | None:
        result = (
            await self._client.table("requests").select("*").eq("id", request_id).limit(1).execute()
        )
        return result.data[0] if result.data else None

    async def set_status(self, request_id: int, status: str) -> None:
        await self._client.table("requests").update({"status": status}).eq("id", request_id).execute()

    async def set_dispatcher_message(self, request_id: int, message_id: int) -> None:
        await self._client.table("requests").update(
            {"dispatcher_message_id": message_id}
        ).eq("id", request_id).execute()

    # --- фото ---

    async def upload_photo(self, path: str, content: bytes) -> str:
        await self._client.storage.from_(PHOTO_BUCKET).upload(
            path, content, {"content-type": "image/jpeg", "upsert": "true"}
        )
        return f"{self._base_url}/storage/v1/object/public/{PHOTO_BUCKET}/{path}"

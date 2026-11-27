"""Склейка альбомов: Telegram шлёт альбом отдельными сообщениями с общим media_group_id."""

import asyncio
from typing import Any

from aiogram import BaseMiddleware
from aiogram.types import Message


class AlbumMiddleware(BaseMiddleware):
    def __init__(self, latency: float = 1.0) -> None:
        self._latency = latency
        self._albums: dict[str, list[Message]] = {}

    async def __call__(self, handler, event: Message, data: dict[str, Any]) -> Any:
        if not isinstance(event, Message) or event.media_group_id is None:
            return await handler(event, data)
        group = self._albums.setdefault(event.media_group_id, [])
        group.append(event)
        if len(group) > 1:
            return None  # альбом обработает хендлер первого сообщения
        await asyncio.sleep(self._latency)
        album = self._albums.pop(event.media_group_id)
        data["album"] = sorted(album, key=lambda message: message.message_id)
        return await handler(event, data)

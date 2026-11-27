"""Разбор свободного текста о поломке через OpenAI (structured output)."""

import json
import logging

from openai import AsyncOpenAI

logger = logging.getLogger(__name__)

CATEGORIES = ["колесо", "двигатель", "тормоза", "электрика", "ДТП", "другое"]
URGENCIES = ["могу ехать", "нужна помощь", "стою на трассе"]
CARGO_STATES = ["гружёный", "пустой"]

FIELDS = ("category", "urgency", "location", "cargo")


def _nullable_enum(values: list[str]) -> dict:
    return {"anyOf": [{"type": "string", "enum": values}, {"type": "null"}]}


_RESPONSE_SCHEMA = {
    "name": "breakdown_report",
    "strict": True,
    "schema": {
        "type": "object",
        "properties": {
            "category": _nullable_enum(CATEGORIES),
            "urgency": _nullable_enum(URGENCIES),
            "location": {"anyOf": [{"type": "string"}, {"type": "null"}]},
            "cargo": _nullable_enum(CARGO_STATES),
        },
        "required": ["category", "urgency", "location", "cargo"],
        "additionalProperties": False,
    },
}

_SYSTEM_PROMPT = """Ты разбираешь сообщение водителя грузовика о поломке машины.
Извлеки из текста четыре поля:
- category — что сломалось: "колесо", "двигатель", "тормоза", "электрика", "ДТП" (авария, столкновение) или "другое";
- urgency — срочность: "могу ехать", "нужна помощь" или "стою на трассе";
- location — место, как его описал водитель (трасса, километр, город), с сохранением его формулировки;
- cargo — "гружёный" или "пустой".
Если информации о поле в тексте нет — ставь null. Ничего не выдумывай."""


class BreakdownParser:
    def __init__(self, api_key: str, model: str) -> None:
        self._client = AsyncOpenAI(api_key=api_key)
        self._model = model

    async def parse(self, text: str) -> dict:
        """Возвращает {category, urgency, location, cargo}; None — поле не найдено."""
        try:
            response = await self._client.chat.completions.create(
                model=self._model,
                temperature=0,
                messages=[
                    {"role": "system", "content": _SYSTEM_PROMPT},
                    {"role": "user", "content": text},
                ],
                response_format={"type": "json_schema", "json_schema": _RESPONSE_SCHEMA},
            )
            raw = json.loads(response.choices[0].message.content)
        except Exception:
            logger.exception("OpenAI недоступен — все поля уточним кнопками")
            return {field: None for field in FIELDS}

        allowed = {"category": CATEGORIES, "urgency": URGENCIES, "cargo": CARGO_STATES}
        result: dict = {}
        for field in FIELDS:
            value = raw.get(field)
            if field == "location":
                value = value.strip() if isinstance(value, str) and value.strip() else None
            elif value not in allowed[field]:
                value = None
            result[field] = value
        return result

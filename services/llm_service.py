from __future__ import annotations

import base64
import json
import re
from typing import Any

import anthropic
from anthropic import AsyncAnthropic


class LLMError(Exception):
    pass


_FENCE_RE = re.compile(r"^```(?:json)?\s*|\s*```$", re.IGNORECASE)


def parse_json_object(text: str) -> dict[str, Any]:
    """Model javobidan JSON obyektini xavfsiz ajratib oladi."""
    cleaned = _FENCE_RE.sub("", text.strip())
    start, end = cleaned.find("{"), cleaned.rfind("}")
    if start == -1 or end <= start:
        raise LLMError("model returned no JSON object")
    try:
        data = json.loads(cleaned[start : end + 1])
    except json.JSONDecodeError:
        raise LLMError("model returned invalid JSON") from None
    if not isinstance(data, dict):
        raise LLMError("JSON is not an object")
    return data


class LLMService:
    def __init__(self, api_key: str, model: str, extraction_model: str) -> None:
        self._client = AsyncAnthropic(api_key=api_key, timeout=90.0, max_retries=2)
        self.model = model
        self.extraction_model = extraction_model

    async def _create(self, *, model: str, system: str, messages: list[dict[str, Any]], max_tokens: int) -> str:
        try:
            resp = await self._client.messages.create(
                model=model, max_tokens=max_tokens, system=system, messages=messages
            )
        except anthropic.APIError as exc:
            raise LLMError(f"LLM API error: {type(exc).__name__}") from None
        text = "".join(block.text for block in resp.content if getattr(block, "type", "") == "text").strip()
        if not text:
            raise LLMError("empty LLM response")
        return text

    async def chat(self, system: str, messages: list[dict[str, Any]], max_tokens: int = 500) -> str:
        return await self._create(model=self.model, system=system, messages=messages, max_tokens=max_tokens)

    async def extract_json(self, system: str, user_text: str) -> dict[str, Any]:
        text = await self._create(
            model=self.extraction_model,
            system=system,
            messages=[{"role": "user", "content": user_text}],
            max_tokens=400,
        )
        return parse_json_object(text)

    async def analyze_image(self, system: str, user_text: str, image_jpeg: bytes) -> dict[str, Any]:
        content = [
            {
                "type": "image",
                "source": {
                    "type": "base64",
                    "media_type": "image/jpeg",
                    "data": base64.b64encode(image_jpeg).decode("ascii"),
                },
            },
            {"type": "text", "text": user_text},
        ]
        text = await self._create(
            model=self.model,
            system=system,
            messages=[{"role": "user", "content": content}],
            max_tokens=1500,
        )
        return parse_json_object(text)

    async def aclose(self) -> None:
        await self._client.close()

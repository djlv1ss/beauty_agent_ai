"""Perfect Corp (YouCam) AI Skin Analysis API klienti (rasmiy Integration Guide asosida).

Oqim (asinxron, task asosida):
  1) POST /s2s/v2.0/file                      -> file_id + vaqtinchalik yuklash URL'i
  2) PUT  <yuklash URL'i>                     -> rasm baytlari (Bearer kalitsiz!)
  3) POST /s2s/<ver>/task/skin-analysis       -> task_id
  4) GET  /s2s/<ver>/task/skin-analysis/<id>  -> task_status: running | success | error
"""
from __future__ import annotations

import asyncio
import logging
import time
from dataclasses import dataclass, field
from typing import Any

import httpx

log = logging.getLogger(__name__)

# ESLATMA: ochiq namunalarga ko'ra ui_score 0-100 va YUQORI ball = teri holati yaxshiroq.
# Birinchi test rasmda tekshirib ko'ring; teskari bo'lsa, shu qiymatni False qiling.
HIGHER_IS_BETTER = True

CONCERN_LABELS = {
    "acne": "akne/toshma",
    "redness": "qizarish",
    "oiliness": "yog'lanish",
    "moisture": "namlik (past bo'lsa quruqlik)",
    "pore": "teshiklar (kengaygan teshik/qora nuqta)",
    "texture": "teri teksturasi",
    "age_spot": "pigmentatsiya/dog'lar",
    "wrinkle": "ajinlar",
    "radiance": "yorqinlik",
    "firmness": "tarangligi",
    "eye_bag": "ko'z osti shishi",
    "dark_circle_v2": "ko'z atrofi qorayishi",
}

_PHOTO_PROBLEM_HINTS = ("face", "light", "angle", "blur", "frontal", "dark", "quality", "illumination", "pose")


class PerfectCorpError(Exception):
    pass


class PerfectCorpPhotoError(PerfectCorpError):
    """Rasm sifati (yuz topilmadi, yorug'lik, burchak) tufayli tahlil bo'lmadi."""


@dataclass
class SkinScores:
    concerns: dict[str, float] = field(default_factory=dict)
    overall: float | None = None
    skin_age: float | None = None

    def to_dict(self) -> dict[str, Any]:
        return {"concerns": self.concerns, "overall": self.overall, "skin_age": self.skin_age}

    def as_prompt_text(self) -> str:
        direction = "yuqori ball = holat yaxshiroq" if HIGHER_IS_BETTER else "yuqori ball = muammo kuchliroq"
        lines = [f"Perfect Corp ballari (AI Skin Analysis, 0-100, {direction}):"]
        for key, score in self.concerns.items():
            lines.append(f"- {key} ({CONCERN_LABELS.get(key, key)}): {score:.0f}")
        if self.overall is not None:
            lines.append(f"- umumiy ball: {self.overall:.0f}")
        if self.skin_age is not None:
            lines.append(f"- taxminiy teri yoshi: {self.skin_age:.0f}")
        return "\n".join(lines) + "\n\n"


class PerfectCorpService:
    def __init__(
        self,
        api_key: str,
        base_url: str = "https://yce-api-01.makeupar.com",
        version: str = "v2.0",
        concerns: list[str] | None = None,
        timeout_s: int = 60,
    ) -> None:
        self._auth = {"Authorization": f"Bearer {api_key}"}
        self._version = version
        self._concerns = concerns or ["acne", "redness", "oiliness", "moisture", "pore", "texture", "age_spot"]
        self._timeout_s = timeout_s
        self._http = httpx.AsyncClient(base_url=base_url, timeout=httpx.Timeout(30.0, connect=10.0))

    # ------------------------------------------------------------------ public
    async def analyze(self, jpeg: bytes) -> SkinScores:
        file_id = await self._upload(jpeg)
        task_id = await self._start_task(file_id)
        return await self._poll(task_id)

    async def aclose(self) -> None:
        await self._http.aclose()

    # ------------------------------------------------------------------ internals
    async def _api(self, method: str, path: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
        try:
            resp = await self._http.request(method, path, json=payload, headers=self._auth)
        except httpx.HTTPError as exc:
            raise PerfectCorpError(f"network error ({type(exc).__name__})") from None
        try:
            body = resp.json()
        except ValueError:
            body = {}
        if not isinstance(body, dict):
            body = {}
        status = body.get("status")
        if resp.status_code >= 400 or (isinstance(status, int) and status >= 400):
            # Hujjat formati: {"status":400,"error":"...","error_code":"InvalidParameters"}
            code = str(body.get("error_code") or "")[:40]
            detail = str(body.get("error") or body.get("message") or "")[:100]
            raise PerfectCorpError(f"HTTP {resp.status_code} {code} {detail}".strip())
        data = body.get("data")
        if not isinstance(data, dict):
            raise PerfectCorpError("unexpected response shape")
        return data

    async def _upload(self, jpeg: bytes) -> str:
        data = await self._api(
            "POST",
            "/s2s/v2.0/file",
            {"files": [{"content_type": "image/jpeg", "file_name": "face.jpg", "file_size": len(jpeg)}]},
        )
        try:
            file_info = data["files"][0]
            file_id = file_info["file_id"]
            req = file_info["requests"][0]
            url, headers = req["url"], req.get("headers") or {}
            method = (req.get("method") or "PUT").upper()
        except (KeyError, IndexError, TypeError):
            raise PerfectCorpError("unexpected file API response") from None
        try:
            # Vaqtinchalik (presigned) URL: Authorization sarlavhasi YUBORILMAYDI
            resp = await self._http.request(method, url, content=jpeg, headers=headers)
        except httpx.HTTPError as exc:
            raise PerfectCorpError(f"upload network error ({type(exc).__name__})") from None
        if resp.status_code >= 400:
            raise PerfectCorpError(f"upload failed HTTP {resp.status_code}")
        return str(file_id)

    async def _start_task(self, file_id: str) -> str:
        data = await self._api(
            "POST",
            f"/s2s/{self._version}/task/skin-analysis",
            {
                "src_file_id": file_id,
                "dst_actions": self._concerns,
                "miniserver_args": {"enable_mask_overlay": False},  # niqob rasmlari kerak emas
                "format": "json",
            },
        )
        task_id = data.get("task_id")
        if not task_id:
            raise PerfectCorpError("no task_id in response")
        return str(task_id)

    async def _poll(self, task_id: str) -> SkinScores:
        deadline = time.monotonic() + self._timeout_s
        delay = 2.0
        while time.monotonic() < deadline:
            data = await self._api("GET", f"/s2s/{self._version}/task/skin-analysis/{task_id}")
            status = data.get("task_status")
            if status == "success":
                return self._parse(data)
            if status == "error":
                raise self._classify_error(data)
            await asyncio.sleep(delay)
            delay = min(delay * 1.3, 5.0)
        raise PerfectCorpError("task timeout")

    @staticmethod
    def _classify_error(data: dict[str, Any]) -> PerfectCorpError:
        err = str(data.get("error") or data.get("error_message") or data.get("message") or "")[:120]
        log.warning("perfectcorp task error: %s", err)
        if any(hint in err.lower() for hint in _PHOTO_PROBLEM_HINTS):
            return PerfectCorpPhotoError(err)
        return PerfectCorpError(f"task error {err}".strip())

    @staticmethod
    def _parse(data: dict[str, Any]) -> SkinScores:
        results = data.get("results")
        output = results.get("output") if isinstance(results, dict) else None
        if not isinstance(output, list) or not output:
            raise PerfectCorpError("no output in results")
        scores = SkinScores()
        for item in output:
            if not isinstance(item, dict):
                continue
            kind = str(item.get("type") or "")
            value = item.get("ui_score")
            if not isinstance(value, (int, float)):
                continue
            if kind in {"all", "overall", "skin_score"}:
                scores.overall = float(value)
            elif kind == "skin_age":
                scores.skin_age = float(value)
            elif kind:
                scores.concerns[kind] = float(value)
        if not scores.concerns:
            raise PerfectCorpError("no concern scores parsed")
        return scores

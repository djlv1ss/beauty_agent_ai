from __future__ import annotations

import asyncio
import io
import os
import re
import uuid
from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken
from PIL import Image, ImageOps, UnidentifiedImageError

Image.MAX_IMAGE_PIXELS = 40_000_000  # decompression bomb'dan himoya

_NAME_RE = re.compile(r"^[0-9a-f]{32}\.jpg(\.enc)?$")


class ImageStorageError(Exception):
    pass


class InvalidImageError(ImageStorageError):
    pass


def _normalize_image(raw: bytes) -> bytes:
    """Rasmni tekshiradi, EXIF (GPS va h.k.)ni olib tashlaydi, JPEG'ga o'tkazadi, hajmini cheklaydi."""
    try:
        with Image.open(io.BytesIO(raw)) as img:
            if img.format not in {"JPEG", "PNG", "WEBP"}:
                raise InvalidImageError("unsupported format")
            img.load()
            fixed = ImageOps.exif_transpose(img)
            if min(fixed.size) < 480:
                raise InvalidImageError("image too small")
            rgb = fixed.convert("RGB")
        rgb.thumbnail((1600, 1600))
        out = io.BytesIO()
        rgb.save(out, "JPEG", quality=88, optimize=True)  # yangi obyekt: metadata yo'q
        return out.getvalue()
    except InvalidImageError:
        raise
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError, ValueError) as exc:
        raise InvalidImageError(type(exc).__name__) from None


class ImageStorage:
    """Rasmlarni ommaviy bo'lmagan papkada, tasodifiy nom bilan (ixtiyoriy shifrlab) saqlaydi."""

    def __init__(self, directory: Path, encryption_key: str = "") -> None:
        self._dir = directory.resolve()
        self._dir.mkdir(parents=True, exist_ok=True)
        try:
            os.chmod(self._dir, 0o700)
        except OSError:
            pass
        self._fernet = Fernet(encryption_key.encode()) if encryption_key else None

    def _path(self, name: str) -> Path:
        if not _NAME_RE.match(name):
            raise ImageStorageError("invalid file name")
        return self._dir / name

    def _write(self, name: str, data: bytes) -> None:
        fd = os.open(self._path(name), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "wb") as f:
            f.write(data)

    async def save(self, raw: bytes) -> str:
        jpeg = await asyncio.to_thread(_normalize_image, raw)
        data = self._fernet.encrypt(jpeg) if self._fernet else jpeg
        name = uuid.uuid4().hex + (".jpg.enc" if self._fernet else ".jpg")
        await asyncio.to_thread(self._write, name, data)
        return name

    async def load(self, name: str) -> bytes:
        path = self._path(name)
        try:
            data = await asyncio.to_thread(path.read_bytes)
        except OSError:
            raise ImageStorageError("image not found") from None
        if name.endswith(".enc"):
            if not self._fernet:
                raise ImageStorageError("encryption key missing")
            try:
                data = self._fernet.decrypt(data)
            except InvalidToken:
                raise ImageStorageError("cannot decrypt image") from None
        return data

    async def delete(self, name: str | None) -> None:
        if not name:
            return
        try:
            path = self._path(name)
        except ImageStorageError:
            return
        await asyncio.to_thread(path.unlink, True)

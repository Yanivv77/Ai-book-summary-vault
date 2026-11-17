"""Local file storage for uploaded books."""

from __future__ import annotations

import hashlib
import shutil
import uuid
from pathlib import Path
from typing import BinaryIO

from app.core.config import get_settings

CHUNK = 1024 * 1024


class UploadTooLargeError(ValueError):
    pass


def book_path(book_id: uuid.UUID, ext: str) -> Path:
    return get_settings().storage_dir / "books" / f"{book_id}.{ext}"


def save_stream(source: BinaryIO, dest: Path, max_bytes: int) -> tuple[int, str]:
    """Copy `source` to `dest` while enforcing a size limit. Returns (size, sha256)."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    digest = hashlib.sha256()
    size = 0
    try:
        with tmp.open("wb") as out:
            while chunk := source.read(CHUNK):
                size += len(chunk)
                if size > max_bytes:
                    raise UploadTooLargeError(f"File exceeds the {max_bytes // CHUNK} MB limit.")
                digest.update(chunk)
                out.write(chunk)
        shutil.move(tmp, dest)
    finally:
        tmp.unlink(missing_ok=True)
    return size, digest.hexdigest()


def delete_file(path: Path) -> None:
    path.unlink(missing_ok=True)

"""Bounded, immutable workspace image snapshots for provider attachments."""
from __future__ import annotations

import base64
import hashlib
from pathlib import Path

from .session import read_result, store_result
from .workspace import WorkspaceError

MAX_IMAGE_BYTES = 10_000_000
MAX_IMAGE_PIXELS = 32_000_000
MAX_ATTACHMENTS = 4


def snapshot_image(path: Path, session_id: str) -> dict:
    import fitz

    if not path.is_file() or path.suffix.lower() not in {".png", ".jpg", ".jpeg"}:
        raise WorkspaceError("view_image requires a workspace PNG or JPEG file")
    if path.stat().st_size > MAX_IMAGE_BYTES:
        raise WorkspaceError("image exceeds the 10 MB limit")
    data = path.read_bytes()
    if len(data) > MAX_IMAGE_BYTES:
        raise WorkspaceError("image exceeds the 10 MB limit")
    try:
        pix = fitz.Pixmap(data)
        if pix.width * pix.height > MAX_IMAGE_PIXELS:
            raise WorkspaceError("image exceeds the 32 megapixel limit")
        width, height = pix.width, pix.height
        if pix.colorspace is None:
            raise WorkspaceError("image has no color data")
        if pix.colorspace.n != 3:
            pix = fitz.Pixmap(fitz.csRGB, pix)
        # Shrink only the model's preview; the source hash identifies the exact
        # crop reviewed by the upstream pipeline, whose bytes remain untouched.
        while max(pix.width, pix.height) > 2048:
            pix.shrink(1)
        preview = pix.tobytes("png")
    except WorkspaceError:
        raise
    except Exception as error:
        raise WorkspaceError("image could not be decoded as PNG/JPEG") from error
    if len(preview) > MAX_IMAGE_BYTES:
        raise WorkspaceError("decoded image exceeds the preview limit")
    data_url = "data:image/png;base64," + base64.b64encode(preview).decode("ascii")
    return {"ref": store_result(session_id, data_url), "source_sha256": hashlib.sha256(data).hexdigest(),
            "preview_sha256": hashlib.sha256(preview).hexdigest(), "width": width, "height": height,
            "preview_width": pix.width, "preview_height": pix.height, "path": str(path)}


def attachment(session_id: str, image: dict) -> dict | None:
    data_url = read_result(session_id, image.get("ref"))
    if not data_url or not data_url.startswith("data:image/png;base64,"):
        return None
    return {"image_data_url": data_url, "source_sha256": image.get("source_sha256"),
            "path": image.get("path")}

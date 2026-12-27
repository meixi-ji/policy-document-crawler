from __future__ import annotations

import logging
from pathlib import Path
import re
from urllib.parse import urlparse

from .client import HttpClient
from .models import AttachmentCandidate

LOGGER = logging.getLogger(__name__)


def safe_filename(name: str, *, extension: str) -> str:
    stem = Path(name).stem if "." in name else name
    stem = re.sub(r'[\\/*?:"<>|\x00-\x1f]', "_", stem).strip(" .")
    stem = re.sub(r"\s+", " ", stem)[:80] or "attachment"
    return f"{stem}{extension}"


def _allowed_extension(url: str, name: str, allowed: tuple[str, ...]) -> str:
    for value in (urlparse(url).path, name):
        suffix = Path(value.lower()).suffix
        if suffix in allowed:
            return suffix
    return ""


def download_attachment(
    client: HttpClient,
    candidate: AttachmentCandidate,
    *,
    output_dir: Path,
    prefix: str,
) -> str | None:
    """Download one public attachment with size and filename safeguards."""

    if not client.is_allowed_url(candidate.url):
        LOGGER.warning("Skipped attachment outside allowed domains: %s", candidate.url)
        return None

    extension = _allowed_extension(
        candidate.url,
        candidate.title,
        client.config.attachment_extensions,
    )
    if not extension:
        return None

    output_dir.mkdir(parents=True, exist_ok=True)
    filename = f"{prefix}_{safe_filename(candidate.title, extension=extension)}"
    destination = output_dir / filename
    if destination.exists():
        return filename

    part_path = destination.with_suffix(destination.suffix + ".part")
    try:
        response = client.get(candidate.url)
        declared_size = int(response.headers.get("content-length") or 0)
        if declared_size > client.config.max_attachment_bytes:
            LOGGER.warning("Skipped oversized attachment: %s", candidate.url)
            return None

        written = 0
        with part_path.open("wb") as handle:
            for chunk in response.iter_content(chunk_size=8192):
                if not chunk:
                    continue
                written += len(chunk)
                if written > client.config.max_attachment_bytes:
                    raise ValueError("attachment exceeds configured size limit")
                handle.write(chunk)

        part_path.replace(destination)
        LOGGER.info("Downloaded %s (%s bytes)", filename, written)
        return filename
    except Exception as exc:
        LOGGER.warning("Attachment download failed for %s: %s", candidate.url, exc)
        if part_path.exists():
            part_path.unlink()
        return None

from __future__ import annotations

from dataclasses import dataclass
import json
import os
from pathlib import Path
from urllib.parse import urlparse


@dataclass(frozen=True)
class CrawlConfig:
    key: str
    province: str
    province_id: str
    city: str
    city_id: str
    county: str
    county_code: str
    document_type: str
    base_url: str
    list_url: str
    list_method: str
    site_code: str
    page_size: int
    max_pages: int
    file_no_regex: str
    allowed_domains: tuple[str, ...]
    cookie_env_var: str
    request_timeout_seconds: int
    max_retries: int
    request_delay_seconds: tuple[float, float]
    page_delay_seconds: tuple[float, float]
    max_attachment_bytes: int
    attachment_extensions: tuple[str, ...]

    @property
    def optional_cookie(self) -> str:
        """Read an optional session cookie from the environment.

        Public pages should normally be accessed without credentials. If a
        target site requires a session, supply it via environment variables
        rather than committing it to the repository.
        """

        return os.getenv(self.cookie_env_var, "").strip()

    @classmethod
    def from_file(cls, path: str | Path) -> "CrawlConfig":
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        data["allowed_domains"] = tuple(data["allowed_domains"])
        data["request_delay_seconds"] = tuple(data["request_delay_seconds"])
        data["page_delay_seconds"] = tuple(data["page_delay_seconds"])
        data["attachment_extensions"] = tuple(
            item.lower() for item in data["attachment_extensions"]
        )
        config = cls(**data)
        config.validate()
        return config

    def validate(self) -> None:
        for value, label in (
            (self.base_url, "base_url"),
            (self.list_url, "list_url"),
        ):
            parsed = urlparse(value)
            if parsed.scheme != "https" or parsed.hostname not in self.allowed_domains:
                raise ValueError(f"{label} must use HTTPS and an allowed domain")

        if self.list_method.upper() not in {"GET", "POST"}:
            raise ValueError("list_method must be GET or POST")
        if self.page_size <= 0 or self.max_pages <= 0:
            raise ValueError("page_size and max_pages must be positive")
        if self.max_attachment_bytes <= 0:
            raise ValueError("max_attachment_bytes must be positive")
        for delay in (self.request_delay_seconds, self.page_delay_seconds):
            if len(delay) != 2 or min(delay) < 0:
                raise ValueError("delay ranges must contain two non-negative values")

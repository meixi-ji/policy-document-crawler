from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class DocumentListItem:
    title: str
    link: str
    file_no: str
    publication_date: str
    writing_date: str


@dataclass(frozen=True)
class AttachmentCandidate:
    title: str
    url: str


@dataclass(frozen=True)
class DetailPage:
    title: str
    content: str
    attachments: tuple[AttachmentCandidate, ...] = ()


@dataclass(frozen=True)
class DocumentRecord:
    province: str
    province_id: str
    city: str
    city_id: str
    county: str
    county_id: str
    title: str
    document_no: str
    document_type: str
    date: str
    url: str
    content: str
    attachments: tuple[str, ...] = field(default_factory=tuple)

    def to_dict(self) -> dict[str, Any]:
        return {
            "province": self.province,
            "province_id": self.province_id,
            "city": self.city,
            "city_id": self.city_id,
            "county": self.county,
            "county_id": self.county_id,
            "title": self.title,
            "document_no": self.document_no,
            "document_type": self.document_type,
            "date": self.date,
            "url": self.url,
            "content": self.content,
            "attachments": ", ".join(self.attachments),
        }


@dataclass(frozen=True)
class CrawlReport:
    pages_attempted: int
    pages_failed: tuple[int, ...]
    records: int
    attachments_downloaded: int
    csv_path: str | None
    xlsx_path: str | None

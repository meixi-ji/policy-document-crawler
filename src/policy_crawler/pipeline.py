from __future__ import annotations

from datetime import datetime
import json
import logging
from pathlib import Path

import pandas as pd

from .attachments import download_attachment
from .client import HttpClient
from .config import CrawlConfig
from .models import CrawlReport, DocumentRecord
from .parsers import parse_detail_page, parse_list_page

LOGGER = logging.getLogger(__name__)


class CrawlPipeline:
    def __init__(
        self,
        config: CrawlConfig,
        *,
        client: HttpClient | None = None,
        output_root: str | Path = "output",
    ) -> None:
        self.config = config
        self.client = client or HttpClient(config)
        self.output_root = Path(output_root)
        self.export_dir = self.output_root / config.key
        self.attachments_dir = self.export_dir / "attachments"

    def build_list_payload(self, page_num: int) -> dict[str, str]:
        return {
            "beginYear": "",
            "govTextnumId": "",
            "topicIds": "",
            "content": "",
            "content_query": "",
            "type": "0",
            "type_query": "",
            "years": "0",
            "year_query": "0",
            "offset": str(page_num - 1),
            "limit": str(self.config.page_size),
            "tzNum": "",
            "siteCode": self.config.site_code,
        }

    def fetch_list_page(self, page_num: int):
        payload = self.build_list_payload(page_num)
        if self.config.list_method == "POST":
            response = self.client.post(self.config.list_url, data=payload)
        else:
            response = self.client.get(self.config.list_url, params=payload)
        return parse_list_page(
            response.text,
            base_url=self.config.base_url,
            page_url=self.config.list_url,
            file_no_regex=self.config.file_no_regex,
        )

    def fetch_detail(self, url: str, fallback_title: str):
        response = self.client.get(url)
        return parse_detail_page(
            response.text,
            fallback_title=fallback_title,
            page_url=url,
            allowed_domains=self.config.allowed_domains,
            allowed_extensions=self.config.attachment_extensions,
        )

    def crawl(self, *, max_pages: int | None = None) -> CrawlReport:
        self.export_dir.mkdir(parents=True, exist_ok=True)
        self.attachments_dir.mkdir(parents=True, exist_ok=True)
        records: list[DocumentRecord] = []
        failed_pages: list[int] = []
        attachments_downloaded = 0
        page_limit = min(max_pages or self.config.max_pages, self.config.max_pages)

        for page_num in range(1, page_limit + 1):
            LOGGER.info("Fetching list page %s/%s", page_num, page_limit)
            try:
                items = self.fetch_list_page(page_num)
            except Exception as exc:
                LOGGER.warning("List page %s failed: %s", page_num, exc)
                failed_pages.append(page_num)
                continue

            if not items:
                LOGGER.info("No records found on page %s; stopping", page_num)
                break

            for item in items:
                try:
                    detail = self.fetch_detail(item.link, item.title)
                except Exception as exc:
                    LOGGER.warning("Detail page failed %s: %s", item.link, exc)
                    detail_content = "[detail page failed]"
                    detail_title = item.title
                    detail_attachments = ()
                else:
                    detail_content = detail.content
                    detail_title = detail.title
                    detail_attachments = detail.attachments

                downloaded: list[str] = []
                for candidate in detail_attachments:
                    filename = download_attachment(
                        self.client,
                        candidate,
                        output_dir=self.attachments_dir,
                        prefix=self.config.county_code,
                    )
                    if filename:
                        downloaded.append(filename)
                        attachments_downloaded += 1
                    self.client.request_delay()

                record = DocumentRecord(
                    province=self.config.province,
                    province_id=self.config.province_id,
                    city=self.config.city,
                    city_id=self.config.city_id,
                    county=self.config.county,
                    county_id=self.config.county_code,
                    title=detail_title,
                    document_no=item.file_no,
                    document_type=self.config.document_type,
                    date=item.publication_date or item.writing_date,
                    url=item.link,
                    content=detail_content,
                    attachments=tuple(downloaded),
                )
                records.append(record)
                self.client.request_delay()

            self.client.page_delay()

        csv_path: str | None = None
        xlsx_path: str | None = None
        if records:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            rows = [record.to_dict() for record in records]
            dataframe = pd.DataFrame(rows)
            csv_file = self.export_dir / f"{self.config.key}_{timestamp}.csv"
            xlsx_file = self.export_dir / f"{self.config.key}_{timestamp}.xlsx"
            dataframe.to_csv(csv_file, index=False, encoding="utf-8-sig")
            dataframe.to_excel(xlsx_file, index=False)
            csv_path = str(csv_file)
            xlsx_path = str(xlsx_file)

        if failed_pages:
            failed_file = self.export_dir / "failed_pages.json"
            failed_file.write_text(json.dumps(failed_pages, indent=2), encoding="utf-8")

        return CrawlReport(
            pages_attempted=page_limit,
            pages_failed=tuple(failed_pages),
            records=len(records),
            attachments_downloaded=attachments_downloaded,
            csv_path=csv_path,
            xlsx_path=xlsx_path,
        )

from __future__ import annotations

import argparse
import logging
from pathlib import Path

from .config import CrawlConfig
from .pipeline import CrawlPipeline


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Download and structure public government policy documents."
    )
    parser.add_argument(
        "--config",
        required=True,
        help="Path to a JSON crawl configuration file.",
    )
    parser.add_argument(
        "--max-pages",
        type=int,
        default=None,
        help="Limit the number of list pages (useful for a small smoke test).",
    )
    parser.add_argument(
        "--output",
        default="output",
        help="Directory for exports and downloaded attachments.",
    )
    parser.add_argument(
        "--log-level",
        default="INFO",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    logging.basicConfig(
        level=getattr(logging, args.log_level),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )

    config = CrawlConfig.from_file(Path(args.config))
    report = CrawlPipeline(
        config,
        output_root=args.output,
    ).crawl(max_pages=args.max_pages)

    logging.getLogger("policy_crawler").info(
        "Finished: %s records, %s attachments, failed pages: %s",
        report.records,
        report.attachments_downloaded,
        list(report.pages_failed),
    )
    if report.csv_path:
        print(f"CSV: {report.csv_path}")
    if report.xlsx_path:
        print(f"XLSX: {report.xlsx_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

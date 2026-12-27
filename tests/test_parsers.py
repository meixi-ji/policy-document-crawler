from pathlib import Path

from policy_crawler.attachments import safe_filename
from policy_crawler.config import CrawlConfig
from policy_crawler.parsers import parse_detail_page, parse_list_page

FIXTURES = Path(__file__).parent / "fixtures"
BASE_URL = "https://www.lnfc.gov.cn"


def test_parse_list_page_filters_non_public_and_extracts_metadata():
    html = (FIXTURES / "list_page.html").read_text(encoding="utf-8")
    items = parse_list_page(
        html,
        base_url=BASE_URL,
        page_url=f"{BASE_URL}/articleweb/searchMessageOpenList.ct",
        file_no_regex="凤政发|凤政办发",
    )

    assert len(items) == 2
    first = items[0]
    assert first.title == "关于加强宠物诊疗价格公示的通知"
    assert first.link == f"{BASE_URL}/article/notice-001"
    assert first.file_no == "凤政发〔2026〕1号"
    assert first.writing_date == "2026-01-02"
    assert first.publication_date == "2026-01-03"

    second = items[1]
    assert second.title == "关于开展春季动物防疫工作的公告"
    assert second.link == f"{BASE_URL}/article/notice-003"
    assert second.file_no == "凤政办发〔2026〕3号"
    assert second.publication_date == "2026-01-06"
    assert second.writing_date == "2026-01-05"


def test_parse_detail_page_extracts_clean_content_and_public_attachments():
    html = (FIXTURES / "detail_page.html").read_text(encoding="utf-8")
    page = parse_detail_page(
        html,
        fallback_title="fallback",
        page_url=f"{BASE_URL}/article/notice-001",
        allowed_domains=("www.lnfc.gov.cn",),
        allowed_extensions=(".pdf", ".png"),
    )

    assert page.title == "关于加强宠物诊疗价格公示的通知"
    assert "各相关单位" in page.content
    assert "打印本页" not in page.content
    assert "should-not-be-extracted" not in page.content
    assert [item.url for item in page.attachments] == [
        f"{BASE_URL}/files/notice.pdf",
        f"{BASE_URL}/images/photo.png",
    ]


def test_config_validates_domains_and_has_no_embedded_cookie(monkeypatch):
    monkeypatch.delenv("POLICY_CRAWLER_COOKIE", raising=False)
    config = CrawlConfig.from_file(
        Path(__file__).parents[1] / "configs" / "fengcheng.json"
    )
    assert config.base_url.startswith("https://")
    assert config.optional_cookie == ""


def test_safe_filename_blocks_path_characters():
    assert safe_filename("../price\\notice:2026?.pdf", extension=".pdf") == (
        "price_notice_2026_.pdf"
    )

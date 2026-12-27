from __future__ import annotations

import posixpath
import re
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup

from .models import AttachmentCandidate, DetailPage, DocumentListItem

NON_PUBLIC_KEYWORDS = (
    "不予公开",
    "涉密",
    "此件不予公开",
    "此件涉密",
    "依申请公开",
    "此文件不公开发布",
    "此件不公开发布",
)

CONTENT_NOISE = (
    "附件：",
    "附件下载",
    "点击下载",
    "打印本页",
    "关闭窗口",
    "信息来源",
    "字体",
    "分享到",
    "发布日期",
    "【字体：",
)


def _clean_text(value: str | None) -> str:
    return " ".join((value or "").split())


def _cell_value_after_label(row, label: str) -> str:
    cells = row.find_all("td")
    for index, cell in enumerate(cells[:-1]):
        if label in _clean_text(cell.get_text(" ", strip=True)):
            return _clean_text(cells[index + 1].get_text(" ", strip=True))
    return ""


def parse_list_page(
    html: str,
    *,
    base_url: str,
    page_url: str,
    file_no_regex: str,
) -> list[DocumentListItem]:
    """Parse a government-document list page into normalised metadata."""

    soup = BeautifulSoup(html, "html.parser")
    rows = soup.find_all("tr", attrs={"height": "25"}) or soup.find_all("tr")
    items: list[DocumentListItem] = []
    seen_links: set[str] = set()

    for row in rows:
        a_tag = row.find("a", href=True)
        if not a_tag or not row.find("td", class_="textC"):
            continue

        href = (a_tag.get("href") or "").strip()
        anchor_text = _clean_text(a_tag.get_text(" ", strip=True))
        if not href or href.lower().startswith("javascript:"):
            continue
        if any(keyword in anchor_text for keyword in NON_PUBLIC_KEYWORDS):
            continue

        title_span = a_tag.find("span", title=True)
        title = _clean_text(
            title_span.get("title") if title_span else ""
        ) or _clean_text(title_span.get_text(" ", strip=True) if title_span else "")
        title = title or anchor_text

        if any(keyword in title for keyword in NON_PUBLIC_KEYWORDS):
            continue

        link = href if href.startswith(("http://", "https://")) else urljoin(page_url, href)
        if not link.startswith("https://") or link in seen_links:
            continue
        seen_links.add(link)

        file_no = ""
        for cell in row.find_all("td"):
            cell_text = _clean_text(cell.get_text(" ", strip=True))
            if len(cell_text) <= 40 and re.search(file_no_regex, cell_text):
                file_no = cell_text
                break
        if not file_no:
            file_no = _cell_value_after_label(row, "发文字号：")

        date_cells = row.find_all("td", class_="color1")
        writing_date = _clean_text(date_cells[0].get_text(" ", strip=True)) if len(date_cells) >= 1 else ""
        publication_date = _clean_text(date_cells[1].get_text(" ", strip=True)) if len(date_cells) >= 2 else ""
        if not publication_date and not writing_date:
            publication_date = _cell_value_after_label(row, "发布日期：")
            writing_date = _cell_value_after_label(row, "成文日期：")

        items.append(
            DocumentListItem(
                title=title,
                link=link,
                file_no=file_no or "null",
                publication_date=publication_date,
                writing_date=writing_date,
            )
        )
    return items


def _extract_paragraphs(elements) -> list[str]:
    paragraphs: list[str] = []
    seen: set[str] = set()
    for element in elements:
        text = _clean_text(element.get_text(" ", strip=True))
        if len(text) < 5 or text in seen:
            continue
        if any(keyword in text for keyword in CONTENT_NOISE):
            continue
        seen.add(text)
        paragraphs.append(text)
    return paragraphs


def extract_detail_content(soup: BeautifulSoup) -> str:
    """Extract body text with progressively broader fallbacks."""

    content = soup.find("div", class_="center-info")
    if not content:
        return ""

    for tag in content.find_all(["script", "style", "noscript"]):
        tag.decompose()

    leaf_divs = [node for node in content.find_all("div") if not node.find("div")]
    paragraphs = _extract_paragraphs(leaf_divs)
    if paragraphs:
        return "\n".join(paragraphs)

    paragraphs = _extract_paragraphs(content.find_all("p"))
    if paragraphs:
        return "\n".join(paragraphs)

    has_only_images = bool(content.find("img")) and not _clean_text(content.get_text(" ", strip=True))
    if has_only_images:
        return ""

    fallback = _clean_text(content.get_text(" ", strip=True))
    return fallback if len(fallback) > 100 else ""


def _url_allowed(url: str, allowed_domains: tuple[str, ...]) -> bool:
    parsed = urlparse(url)
    return parsed.scheme == "https" and parsed.hostname in allowed_domains


def _extension_for(url: str, title: str, allowed_extensions: tuple[str, ...]) -> str:
    candidates = [urlparse(url).path, title]
    for candidate in candidates:
        suffix = posixpath.splitext(candidate.lower())[1]
        if suffix in allowed_extensions:
            return suffix
    return ""


def extract_attachment_candidates(
    soup: BeautifulSoup,
    *,
    page_url: str,
    allowed_domains: tuple[str, ...],
    allowed_extensions: tuple[str, ...],
) -> tuple[AttachmentCandidate, ...]:
    root = soup.find("div", class_="center-info") or soup
    candidates: list[AttachmentCandidate] = []
    seen: set[str] = set()

    for tag_name, attr in (("a", "href"), ("img", "src")):
        for tag in root.find_all(tag_name):
            raw_url = (tag.get(attr) or "").strip()
            if not raw_url:
                continue
            url = urljoin(page_url, raw_url)
            if not _url_allowed(url, allowed_domains):
                continue

            title = _clean_text(tag.get("title") or tag.get("alt") or tag.get_text(" ", strip=True))
            extension = _extension_for(url, title, allowed_extensions)
            if not extension:
                continue
            if url in seen:
                continue
            seen.add(url)
            fallback_title = posixpath.basename(urlparse(url).path) or f"attachment{extension}"
            candidates.append(AttachmentCandidate(title=title or fallback_title, url=url))

    return tuple(candidates)


def parse_detail_page(
    html: str,
    *,
    fallback_title: str,
    page_url: str,
    allowed_domains: tuple[str, ...],
    allowed_extensions: tuple[str, ...],
) -> DetailPage:
    soup = BeautifulSoup(html, "html.parser")
    heading = soup.find("h1") or soup.find("div", class_="center-title")
    title = _clean_text(heading.get_text(" ", strip=True)) if heading else fallback_title
    content = extract_detail_content(soup)
    attachments = extract_attachment_candidates(
        soup,
        page_url=page_url,
        allowed_domains=allowed_domains,
        allowed_extensions=allowed_extensions,
    )
    return DetailPage(
        title=title or fallback_title,
        content=content,
        attachments=attachments,
    )

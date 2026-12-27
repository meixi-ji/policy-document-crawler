from __future__ import annotations

from http.cookies import SimpleCookie
import logging
import random
import time
from urllib.parse import urljoin, urlparse

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from .config import CrawlConfig

LOGGER = logging.getLogger(__name__)


class HttpClient:
    """Small wrapper around requests with TLS verification and retries."""

    def __init__(
        self,
        config: CrawlConfig,
        session: requests.Session | None = None,
    ) -> None:
        self.config = config
        self.session = session or requests.Session()
        self.session.verify = True
        self.session.headers.update(
            {
                "Accept": (
                    "text/html,application/xhtml+xml,application/xml;q=0.9,"
                    "image/avif,image/webp,*/*;q=0.8"
                ),
                "Accept-Language": "zh-CN,zh;q=0.9",
                "User-Agent": (
                    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/144.0.0.0 Safari/537.36"
                ),
            }
        )

        retry = Retry(
            total=config.max_retries,
            connect=config.max_retries,
            read=config.max_retries,
            status=config.max_retries,
            backoff_factor=1.5,
            status_forcelist=(408, 429, 500, 502, 503, 504),
            allowed_methods=frozenset({"GET", "POST"}),
            respect_retry_after_header=True,
            raise_on_status=False,
        )
        adapter = HTTPAdapter(
            max_retries=retry,
            pool_connections=10,
            pool_maxsize=10,
        )
        self.session.mount("https://", adapter)
        self.session.mount("http://", adapter)

        cookie = config.optional_cookie
        if cookie:
            parsed = SimpleCookie()
            parsed.load(cookie)
            for name, morsel in parsed.items():
                self.session.cookies.set(name, morsel.value)

    def resolve(self, url: str, base: str | None = None) -> str:
        return urljoin(base or self.config.base_url, url)

    def is_allowed_url(self, url: str) -> bool:
        parsed = urlparse(url)
        return parsed.scheme == "https" and parsed.hostname in self.config.allowed_domains

    def request(
        self,
        method: str,
        url: str,
        *,
        params: dict[str, str] | None = None,
        data: dict[str, str] | None = None,
    ) -> requests.Response:
        if not self.is_allowed_url(url):
            raise ValueError(f"Refusing URL outside allowed HTTPS domains: {url}")

        LOGGER.debug("Request %s %s", method.upper(), url)
        response = self.session.request(
            method.upper(),
            url,
            params=params,
            data=data,
            timeout=self.config.request_timeout_seconds,
            allow_redirects=True,
        )
        response.raise_for_status()
        if response.encoding in {None, "ISO-8859-1"}:
            response.encoding = "utf-8"
        return response

    def get(self, url: str, **kwargs: object) -> requests.Response:
        return self.request("GET", url, **kwargs)

    def post(self, url: str, **kwargs: object) -> requests.Response:
        return self.request("POST", url, **kwargs)

    def request_delay(self) -> None:
        low, high = self.config.request_delay_seconds
        if high > 0:
            time.sleep(random.uniform(low, high))

    def page_delay(self) -> None:
        low, high = self.config.page_delay_seconds
        if high > 0:
            time.sleep(random.uniform(low, high))

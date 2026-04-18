import random
import time
from abc import ABC, abstractmethod
from typing import List, Optional

import requests
from bs4 import BeautifulSoup
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type

from config import settings
from utils.logger import get_logger
from utils.validators import normalize_date, normalize_tipo, normalize_provincia

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:125.0) Gecko/20100101 Firefox/125.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_4_1) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.4.1 Safari/605.1.15",
]


class BaseScraper(ABC):
    """Abstract base class for all running race scrapers."""

    source_name: str = "base"
    base_url: str = ""

    def __init__(self):
        self.log = get_logger(self.__class__.__name__)
        self.session = requests.Session()
        self._request_count = 0
        self._error_count = 0

    def _get_headers(self) -> dict:
        return {
            "User-Agent": random.choice(USER_AGENTS),
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
            "Accept-Language": "es-ES,es;q=0.9,en;q=0.8",
            "Accept-Encoding": "gzip, deflate",
            "Connection": "keep-alive",
            "Upgrade-Insecure-Requests": "1",
        }

    def _rate_limit(self):
        delay = random.uniform(settings.scraper_delay_min, settings.scraper_delay_max)
        time.sleep(delay)

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        retry=retry_if_exception_type((requests.ConnectionError, requests.Timeout)),
        reraise=True,
    )
    def _get(self, url: str, params: Optional[dict] = None) -> Optional[requests.Response]:
        """HTTP GET with retry, rate limiting, and rotating user agent."""
        self._rate_limit()
        try:
            resp = self.session.get(
                url,
                headers=self._get_headers(),
                params=params,
                timeout=settings.scraper_timeout,
                allow_redirects=True,
            )
            self._request_count += 1
            resp.raise_for_status()
            self.log.debug(f"GET {resp.url} -> {resp.status_code}")
            return resp
        except requests.HTTPError as e:
            self._error_count += 1
            self.log.warning(f"HTTP error {e.response.status_code} for {url}")
            return None
        except Exception as e:
            self._error_count += 1
            self.log.error(f"Request failed for {url}: {e}")
            raise

    def _parse_html(self, html: str) -> BeautifulSoup:
        return BeautifulSoup(html, "lxml")

    def _normalize_carrera(self, raw: dict) -> dict:
        """Apply normalizations to a raw scraped dict."""
        if raw.get("fecha"):
            raw["fecha"] = normalize_date(str(raw["fecha"]))
        if raw.get("tipo"):
            raw["tipo"] = normalize_tipo(raw["tipo"])
        if raw.get("provincia"):
            raw["provincia"] = normalize_provincia(raw["provincia"])
        for field in ("nombre", "ciudad", "distancia", "precio", "organizador", "descripcion"):
            if raw.get(field):
                raw[field] = raw[field].strip()
        raw["source_web"] = self.source_name
        return raw

    @abstractmethod
    def scrape(self) -> List[dict]:
        """
        Main entry point. Must return a list of carrera dicts.
        Each dict should contain at minimum: nombre, fecha, provincia, source_web.
        """
        ...

    def run(self) -> List[dict]:
        """Execute the scraper with logging and error handling."""
        self.log.info(f"Iniciando scraper: {self.source_name}")
        start = time.time()
        results = []
        try:
            raw_results = self.scrape()
            for item in raw_results:
                try:
                    results.append(self._normalize_carrera(item))
                except Exception as e:
                    self.log.warning(f"Error normalizando item: {e} | {item}")
        except Exception as e:
            self.log.error(f"Error fatal en scraper {self.source_name}: {e}")
        elapsed = time.time() - start
        self.log.info(
            f"Scraper {self.source_name} finalizado: "
            f"{len(results)} carreras en {elapsed:.1f}s "
            f"({self._request_count} requests, {self._error_count} errores)"
        )
        return results

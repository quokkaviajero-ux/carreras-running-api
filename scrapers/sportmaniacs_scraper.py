"""
Scraper para sportmaniacs.com
Plataforma de inscripciones y calendario de eventos deportivos.
"""
from typing import List, Optional
from urllib.parse import urljoin
import re

from .base_scraper import BaseScraper


class SportmaniacsScraper(BaseScraper):
    source_name = "sportmaniacs"
    base_url = "https://www.sportmaniacs.com"
    # Sportmaniacs uses a search/filter API endpoint
    events_url = "https://www.sportmaniacs.com/es/servicios/buscar-evento"

    SPORT_TYPES = ["running", "trail-running", "maraton", "media-maraton"]

    def scrape(self) -> List[dict]:
        carreras = []

        for sport in self.SPORT_TYPES:
            sport_carreras = self._scrape_sport(sport)
            carreras.extend(sport_carreras)
            self.log.info(f"Sport '{sport}': {len(sport_carreras)} carreras")

        return carreras

    def _scrape_sport(self, sport: str) -> List[dict]:
        carreras = []
        page = 1

        while page <= 10:
            url = f"{self.events_url}/{sport}/"
            params = {"pag": page} if page > 1 else {}

            resp = self._get(url, params=params)
            if not resp:
                break

            soup = self._parse_html(resp.text)
            page_carreras = self._parse_page(soup, sport)

            if not page_carreras:
                break

            carreras.extend(page_carreras)

            if not self._has_next_page(soup):
                break
            page += 1

        return carreras

    def _parse_page(self, soup, sport: str) -> List[dict]:
        carreras = []
        items = (
            soup.select("article.event-card")
            or soup.select("div.event-item")
            or soup.select("li.event")
            or soup.select(".search-result-item")
            or soup.select("[class*='event']")
        )
        for item in items:
            c = self._parse_item(item, sport)
            if c:
                carreras.append(c)
        return carreras

    def _parse_item(self, item, sport: str) -> Optional[dict]:
        try:
            nombre_el = (
                item.select_one("h2 a") or item.select_one("h3 a")
                or item.select_one(".event-name a") or item.select_one(".nombre a")
                or item.select_one("a.event-link")
            )
            if not nombre_el:
                return None

            nombre = nombre_el.get_text(strip=True)
            url_info = nombre_el.get("href", "")
            if url_info and not url_info.startswith("http"):
                url_info = urljoin(self.base_url, url_info)

            fecha_el = item.select_one("time") or item.select_one(".fecha") or item.select_one(".event-date")
            fecha = ""
            if fecha_el:
                fecha = fecha_el.get("datetime") or fecha_el.get_text(strip=True)

            # Location
            provincia = ""
            ciudad = ""
            lugar_el = (
                item.select_one(".location") or item.select_one(".lugar")
                or item.select_one(".city") or item.select_one("[class*='location']")
            )
            if lugar_el:
                text = lugar_el.get_text(strip=True)
                match = re.search(r"\(([^)]+)\)", text)
                if match:
                    provincia = match.group(1)
                    ciudad = text[:text.index("(")].strip()
                else:
                    parts = [p.strip() for p in text.split(",")]
                    provincia = parts[-1] if parts else text
                    ciudad = parts[0] if len(parts) > 1 else ""

            # Map sport to tipo
            tipo_map = {
                "running": "Ruta",
                "trail-running": "Trail",
                "maraton": "Maratón",
                "media-maraton": "Media Maratón",
            }
            tipo = tipo_map.get(sport, "Ruta")

            dist_el = item.select_one(".distancia") or item.select_one("[class*='km']")
            distancia = dist_el.get_text(strip=True) if dist_el else ""

            precio_el = item.select_one(".precio") or item.select_one(".price")
            precio = precio_el.get_text(strip=True) if precio_el else ""

            url_inscripcion_el = item.select_one("a[href*='inscripcion']") or item.select_one("a[href*='register']")
            url_inscripcion = ""
            if url_inscripcion_el:
                href = url_inscripcion_el.get("href", "")
                url_inscripcion = href if href.startswith("http") else urljoin(self.base_url, href)

            if not nombre or not fecha:
                return None

            return {
                "nombre": nombre,
                "fecha": fecha,
                "provincia": provincia,
                "ciudad": ciudad,
                "tipo": tipo,
                "distancia": distancia,
                "precio": precio,
                "url_info": url_info,
                "url_inscripcion": url_inscripcion,
            }
        except Exception as e:
            self.log.debug(f"Error parseando item sportmaniacs: {e}")
            return None

    def _has_next_page(self, soup) -> bool:
        return bool(
            soup.select_one("a[rel='next']")
            or soup.select_one(".pagination .next:not(.disabled)")
            or soup.select_one("a.siguiente:not(.disabled)")
        )

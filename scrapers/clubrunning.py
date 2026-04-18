"""
Scraper para clubrunning.es
Calendario de carreras populares confirmadas en España.
"""
from typing import List, Optional
from urllib.parse import urljoin

from .base_scraper import BaseScraper


class ClubRunningScraper(BaseScraper):
    source_name = "clubrunning"
    base_url = "https://www.clubrunning.es"
    calendar_url = "https://www.clubrunning.es/calendario/"

    def _get_headers(self) -> dict:
        return {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
            "Accept-Language": "es-ES,es;q=0.9,en;q=0.8",
            "Accept-Encoding": "gzip, deflate, br",
            "Connection": "keep-alive",
            "Upgrade-Insecure-Requests": "1",
            "Referer": "https://www.google.es/",
            "Cache-Control": "max-age=0",
            "Sec-Fetch-Dest": "document",
            "Sec-Fetch-Mode": "navigate",
            "Sec-Fetch-Site": "none",
            "Sec-Fetch-User": "?1",
        }

    def scrape(self) -> List[dict]:
        carreras = []
        page = 1

        while page <= 20:
            url = self.calendar_url if page == 1 else f"{self.calendar_url}?pagina={page}"
            resp = self._get(url)
            if not resp:
                break

            soup = self._parse_html(resp.text)
            page_carreras = self._parse_page(soup)

            if not page_carreras:
                break

            carreras.extend(page_carreras)
            self.log.info(f"Página {page}: {len(page_carreras)} carreras")

            if not self._has_next_page(soup):
                break
            page += 1

        return carreras

    def _parse_page(self, soup) -> List[dict]:
        carreras = []
        items = (
            soup.select("article.race-card") or
            soup.select("div.race-item") or
            soup.select("li.race") or
            soup.select("[class*='carrera']") or
            soup.select("article") or
            soup.select(".calendar-item")
        )
        for item in items:
            c = self._parse_item(item)
            if c:
                carreras.append(c)
        return carreras

    def _parse_item(self, item) -> Optional[dict]:
        try:
            nombre_el = (
                item.select_one("h2 a") or item.select_one("h3 a") or
                item.select_one("h2") or item.select_one("h3") or
                item.select_one(".race-name") or item.select_one(".nombre")
            )
            if not nombre_el:
                return None

            nombre = nombre_el.get_text(strip=True)
            url_info = ""
            a = nombre_el if nombre_el.name == "a" else nombre_el.find("a")
            if a:
                href = a.get("href", "")
                url_info = href if href.startswith("http") else urljoin(self.base_url, href)

            fecha_el = (
                item.select_one("time") or item.select_one(".fecha") or
                item.select_one(".date") or item.select_one("[class*='date']")
            )
            fecha = ""
            if fecha_el:
                fecha = fecha_el.get("datetime") or fecha_el.get_text(strip=True)

            lugar_el = (
                item.select_one(".location") or item.select_one(".lugar") or
                item.select_one(".city") or item.select_one("[class*='location']") or
                item.select_one("[class*='lugar']")
            )
            provincia = ""
            ciudad = ""
            if lugar_el:
                text = lugar_el.get_text(strip=True)
                parts = [p.strip() for p in text.split(",")]
                if len(parts) >= 2:
                    ciudad = parts[0]
                    provincia = parts[-1]
                else:
                    provincia = text

            tipo_el = (
                item.select_one(".type") or item.select_one(".tipo") or
                item.select_one("[class*='type']") or item.select_one(".modalidad")
            )
            tipo = "Ruta"
            if tipo_el:
                t = tipo_el.get_text(strip=True).lower()
                if "trail" in t:
                    tipo = "Trail"
                elif "cross" in t:
                    tipo = "Cross"
                elif "maraton" in t or "maratón" in t:
                    tipo = "Maratón"
                elif "media" in t:
                    tipo = "Media Maratón"

            dist_el = (
                item.select_one(".distance") or item.select_one(".distancia") or
                item.select_one("[class*='km']") or item.select_one("[class*='dist']")
            )
            distancia = dist_el.get_text(strip=True) if dist_el else ""

            if not nombre or not fecha:
                return None

            return {
                "nombre": nombre,
                "fecha": fecha,
                "provincia": provincia,
                "ciudad": ciudad,
                "tipo": tipo,
                "distancia": distancia,
                "url_info": url_info,
                "url_inscripcion": "",
            }
        except Exception as e:
            self.log.debug(f"Error parseando item clubrunning: {e}")
            return None

    def _has_next_page(self, soup) -> bool:
        return bool(
            soup.select_one("a[rel='next']") or
            soup.select_one(".pagination .next:not(.disabled)") or
            soup.select_one("a.siguiente")
        )
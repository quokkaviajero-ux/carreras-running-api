"""
Scraper para carrerasdemontana.com
Especializado en Trail Running y carreras de montaña en España.
"""
from typing import List, Optional
from urllib.parse import urljoin
import re

from .base_scraper import BaseScraper


class CarrerasMontanaScraper(BaseScraper):
    source_name = "carrerasdemontana"
    base_url = "https://www.carrerasdemontana.com"
    calendar_url = "https://www.carrerasdemontana.com/calendario/"

    def scrape(self) -> List[dict]:
        carreras = []
        page = 1

        while page <= 20:
            url = self.calendar_url if page == 1 else f"{self.calendar_url}page/{page}/"
            resp = self._get(url)
            if not resp:
                break

            soup = self._parse_html(resp.text)
            page_carreras = self._parse_page(soup)

            if not page_carreras:
                break

            carreras.extend(page_carreras)
            self.log.debug(f"Página {page}: {len(page_carreras)} carreras")

            if not self._has_next_page(soup):
                break
            page += 1

        return carreras

    def _parse_page(self, soup) -> List[dict]:
        carreras = []
        items = (
            soup.select("article.type-carrera")
            or soup.select("div.carrera-item")
            or soup.select("article.post")
            or soup.select(".carrera")
        )
        for item in items:
            c = self._parse_item(item)
            if c:
                carreras.append(c)
        return carreras

    def _parse_item(self, item) -> Optional[dict]:
        try:
            nombre_el = (
                item.select_one("h2.entry-title a") or item.select_one("h2 a")
                or item.select_one("h3 a") or item.select_one(".entry-title a")
            )
            if not nombre_el:
                return None

            nombre = nombre_el.get_text(strip=True)
            url_info = nombre_el.get("href", "")
            if url_info and not url_info.startswith("http"):
                url_info = urljoin(self.base_url, url_info)

            # Date
            fecha_el = item.select_one("time.entry-date") or item.select_one("time") or item.select_one(".fecha")
            fecha = ""
            if fecha_el:
                fecha = fecha_el.get("datetime") or fecha_el.get_text(strip=True)

            # Province / location from meta or tags
            provincia = ""
            ciudad = ""

            # Often in custom fields or category tags
            tags = item.select("a[rel='tag']") or item.select(".tags a") or item.select(".cat-links a")
            for tag in tags:
                tag_text = tag.get_text(strip=True)
                # Province tags are capitalized single words or known province names
                if len(tag_text) > 3 and tag_text.replace(" ", "").isalpha():
                    provincia = tag_text
                    break

            lugar_el = item.select_one(".lugar") or item.select_one(".localidad") or item.select_one("[class*='location']")
            if lugar_el:
                parts = [p.strip() for p in lugar_el.get_text().split(",")]
                if len(parts) >= 2:
                    ciudad = parts[0]
                    provincia = parts[-1]
                elif parts:
                    provincia = parts[0]

            # All mountain races default to Trail
            tipo_el = item.select_one(".tipo") or item.select_one(".modalidad")
            tipo = tipo_el.get_text(strip=True) if tipo_el else "Trail"

            dist_el = item.select_one(".distancia") or item.select_one("[class*='km']") or item.select_one("[class*='dist']")
            distancia = dist_el.get_text(strip=True) if dist_el else ""

            desnivel_el = item.select_one(".desnivel") or item.select_one("[class*='desnivel']")
            desnivel = desnivel_el.get_text(strip=True) if desnivel_el else ""

            if not nombre or not fecha:
                return None

            return {
                "nombre": nombre,
                "fecha": fecha,
                "provincia": provincia,
                "ciudad": ciudad,
                "tipo": tipo,
                "distancia": distancia,
                "desnivel": desnivel,
                "url_info": url_info,
            }
        except Exception as e:
            self.log.debug(f"Error parseando item carrerasdemontana: {e}")
            return None

    def _has_next_page(self, soup) -> bool:
        return bool(
            soup.select_one("a.next.page-numbers")
            or soup.select_one("a[rel='next']")
            or soup.select_one(".nav-links a.next")
        )

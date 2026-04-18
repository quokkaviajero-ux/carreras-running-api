"""
Scraper para carreras.zonarunners.es

Estructura HTML (verificada marzo 2026):
- URL: https://carreras.zonarunners.es/ (toda la lista en una sola página, sin paginación URL)
- Contenedor: tr con td que contiene div.event-date y td que contiene div.event-wrap
- Fecha: div.event-date > p (día de semana), span (nº día), p:last (nombre mes en inglés)
- Nombre: div.event-wrap h3 (texto antes del enlace interior)
- Provincia: div.event-wrap p.organizers
- Distancia: div.event-wrap .r-no span
- URL oficial: div.event-wrap a[href] (enlace externo a web oficial)
"""
from typing import List, Optional
from urllib.parse import urljoin
import re

from .base_scraper import BaseScraper
from utils.validators import clasificar_tipo_carrera

MONTH_EN = {
    "january": 1, "february": 2, "march": 3, "april": 4, "may": 5, "june": 6,
    "july": 7, "august": 8, "september": 9, "october": 10, "november": 11, "december": 12,
}


class ZonaRunnersScraper(BaseScraper):
    source_name = "zonarunners"
    base_url = "https://carreras.zonarunners.es"

    def scrape(self) -> List[dict]:
        resp = self._get(self.base_url + "/")
        if not resp:
            self.log.warning("Sin respuesta de zonarunners")
            return []

        soup = self._parse_html(resp.text)
        carreras = self._parse_page(soup)
        self.log.info(f"zonarunners: {len(carreras)} carreras")
        return carreras

    def _parse_page(self, soup) -> List[dict]:
        carreras = []
        # Each race is a tr containing a div.event-date and a div.event-wrap
        for event_date_div in soup.select("div.event-date"):
            tr = event_date_div.find_parent("tr")
            if not tr:
                continue
            event_wrap_div = tr.select_one("div.event-wrap")
            if not event_wrap_div:
                continue
            c = self._parse_item(event_date_div, event_wrap_div)
            if c:
                carreras.append(c)
        return carreras

    def _parse_item(self, date_div, wrap_div) -> Optional[dict]:
        try:
            # Date: p (weekday), span (day number), p (month name in English)
            ps = date_div.find_all("p")
            span = date_div.find("span")
            day_num = int(span.get_text(strip=True)) if span else 0
            month_name = ps[-1].get_text(strip=True).lower() if ps else ""
            month_num = MONTH_EN.get(month_name, 0)

            # Year: not explicit; pick the year that makes the date closest to today,
            # preferring dates no more than 30 days in the past over future dates.
            import datetime
            today = datetime.date.today()
            if month_num and day_num:
                try:
                    d_this = datetime.date(today.year, month_num, day_num)
                except ValueError:
                    fecha = ""
                else:
                    d_next = datetime.date(today.year + 1, month_num, day_num)
                    # Use this year unless it's more than 30 days in the past
                    if (today - d_this).days > 30:
                        year = today.year + 1
                    else:
                        year = today.year
                    fecha = f"{year}-{month_num:02d}-{day_num:02d}"
            else:
                fecha = ""

            # Name: h3 text, stripping any nested links' text
            h3 = wrap_div.select_one("h3")
            if not h3:
                return None
            # Remove the nested link (official website anchor) text from h3
            for a in h3.find_all("a"):
                a.decompose()
            nombre = h3.get_text(strip=True)
            if not nombre:
                return None

            # Official website URL (if present, re-fetch from original wrap_div)
            url_el = wrap_div.select_one("a[href]")
            url_info = url_el.get("href", "") if url_el else ""

            # Province
            prov_el = wrap_div.select_one("p.organizers")
            provincia = prov_el.get_text(strip=True) if prov_el else ""

            # Distance
            dist_el = wrap_div.select_one(".r-no span")
            distancia = dist_el.get_text(strip=True) if dist_el else ""

            if not nombre or not fecha:
                return None

            return {
                "nombre": nombre,
                "fecha": fecha,
                "provincia": provincia,
                "ciudad": "",
                "tipo": clasificar_tipo_carrera(nombre, distancia),
                "distancia": distancia,
                "url_info": url_info,
            }
        except Exception as e:
            self.log.debug(f"Error parseando item zonarunners: {e}")
            return None

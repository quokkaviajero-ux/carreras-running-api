"""
Scraper para runnea.com - calendario de carreras populares.

Estructura HTML (verificada marzo 2026):
- URL base: https://www.runnea.com/carreras-populares/calendario/
- Paginación: /calendario/2/, /calendario/3/, etc.
- Contenedor: div.card.card-races
- Nombre: h2 (vía el título del enlace)
- Fecha: tr.date td  (formato "DD-MM-YYYY")
- Provincia: tr.location td
- Distancia: tr.distance td
- URL: primer a[href] del card
"""
from typing import List, Optional
from urllib.parse import urljoin

from .base_scraper import BaseScraper
from utils.validators import clasificar_tipo_carrera


class RunneaScraper(BaseScraper):
    source_name = "runnea"
    base_url = "https://www.runnea.com"
    calendar_url = "https://www.runnea.com/carreras-populares/calendario/"

    MAX_PAGES = 50

    def scrape(self) -> List[dict]:
        carreras = []

        for page in range(1, self.MAX_PAGES + 1):
            if page == 1:
                url = self.calendar_url
            else:
                url = f"{self.calendar_url}{page}/"

            resp = self._get(url)
            if not resp:
                self.log.warning(f"Sin respuesta en página {page}, deteniendo")
                break

            soup = self._parse_html(resp.text)
            page_carreras = self._parse_page(soup)

            if not page_carreras:
                self.log.info(f"Página {page} vacía, fin de paginación")
                break

            carreras.extend(page_carreras)
            self.log.debug(f"Página {page}: {len(page_carreras)} carreras (total: {len(carreras)})")

            if not self._has_next_page(soup):
                break

        return carreras

    def _parse_page(self, soup) -> List[dict]:
        carreras = []
        for item in soup.select("div.card.card-races"):
            c = self._parse_item(item)
            if c:
                carreras.append(c)
        return carreras

    def _parse_item(self, item) -> Optional[dict]:
        try:
            # Name from h2
            nombre_el = item.select_one("h2")
            if not nombre_el:
                return None
            nombre = nombre_el.get_text(strip=True)

            # URL from first link
            link_el = item.select_one("a[href]")
            url_info = ""
            if link_el:
                url_info = link_el.get("href", "")
                if url_info and not url_info.startswith("http"):
                    url_info = urljoin(self.base_url, url_info)

            # Date: tr.date td or tr with class 'date'
            fecha_el = item.select_one("tr.date td")
            fecha = fecha_el.get_text(strip=True) if fecha_el else ""

            # Province/location
            loc_el = item.select_one("tr.location td")
            provincia = loc_el.get_text(strip=True) if loc_el else ""

            # Distance
            dist_el = item.select_one("tr.distance td")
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
            self.log.debug(f"Error parseando item runnea: {e}")
            return None

    def _has_next_page(self, soup) -> bool:
        # Runnea pagination: next button has icon-chevron-right when more pages exist
        return bool(
            soup.select_one(".icon-chevron-right") or
            soup.select_one("a[rel='next']")
        )

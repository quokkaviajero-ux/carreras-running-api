"""
Scraper para runedia.mundodeportivo.com - mayor base de datos de carreras populares de España.
Navega el calendario paginado en /calendario-carreras/

Estructura HTML (verificada marzo 2026):
- Contenedor: div.item-cursa
- Nombre: a.nom-cursa
- Día: span.dia (ej: "J-12")
- Mes: span.mes (ej: "Marzo")
- Lugar: span.lloc (ej: "València, Alcàntera de Xúquer")
- Tipo+Distancia: primeros dos span dentro del bloque de iconos
- Paginación: /calendario-carreras/ (p0) y /calendario-carreras/pais/comunidad/provincia/tipo/distancia/fecha/0/0/{N}/ (p>0)
"""
from typing import List, Optional
from urllib.parse import urljoin
import re

from .base_scraper import BaseScraper
from utils.validators import clasificar_tipo_carrera

MONTH_ES = {
    "enero": 1, "febrero": 2, "marzo": 3, "abril": 4, "mayo": 5, "junio": 6,
    "julio": 7, "agosto": 8, "septiembre": 9, "octubre": 10, "noviembre": 11, "diciembre": 12,
}


class RunediaScraper(BaseScraper):
    source_name = "runedia"
    base_url = "https://runedia.mundodeportivo.com"
    calendar_path = "/calendario-carreras/"

    # URL template for pages > 0
    PAGINATED_PATH = "/calendario-carreras/pais/comunidad/provincia/tipo/distancia/fecha/0/0/{page}/"

    MAX_PAGES = 30

    def scrape(self) -> List[dict]:
        carreras = []
        page = 0

        while page <= self.MAX_PAGES:
            if page == 0:
                url = urljoin(self.base_url, self.calendar_path)
            else:
                url = urljoin(self.base_url, self.PAGINATED_PATH.format(page=page))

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
            self.log.info(f"Página {page}: {len(page_carreras)} carreras (total: {len(carreras)})")

            if not self._has_next_page(soup):
                break
            page += 1

        return carreras

    def _parse_page(self, soup) -> List[dict]:
        # Extract year from the month header (e.g. "MARZO 2026")
        year_by_month = {}
        current_year = None
        current_month = None

        for el in soup.select("div.cal-container-llistat-barra-mes span"):
            text = el.get_text(strip=True).upper()
            match = re.search(r"(\w+)\s+(\d{4})", text)
            if match:
                mes_name = match.group(1).lower()
                year = int(match.group(2))
                mes_num = MONTH_ES.get(mes_name)
                if mes_num:
                    year_by_month[mes_num] = year
                    if current_year is None:
                        current_year = year
                        current_month = mes_num

        # Fallback: use the data-any-ini attribute
        if not current_year:
            carr_el = soup.select_one("[data-any-ini]")
            if carr_el:
                current_year = int(carr_el.get("data-any-ini", 2026))

        carreras = []
        for item in soup.select("div.item-cursa"):
            carrera = self._parse_item(item, year_by_month, current_year)
            if carrera:
                carreras.append(carrera)

        return carreras

    def _parse_item(self, item, year_by_month: dict, default_year: int) -> Optional[dict]:
        try:
            # Name and URL
            nombre_el = item.select_one("a.nom-cursa")
            if not nombre_el:
                return None
            nombre = nombre_el.get_text(strip=True)
            url_info = nombre_el.get("href", "")
            if url_info and not url_info.startswith("http"):
                url_info = urljoin(self.base_url, url_info)

            # Date: "J-12" in span.dia and "Marzo" in span.mes
            dia_el = item.select_one("span.dia")
            mes_el = item.select_one("span.mes")
            fecha = ""
            if dia_el and mes_el:
                dia_text = dia_el.get_text(strip=True)
                mes_text = mes_el.get_text(strip=True).lower()
                # dia_text format: "J-12" or "12"
                dia_match = re.search(r"(\d+)", dia_text)
                dia = int(dia_match.group(1)) if dia_match else 0
                mes_num = MONTH_ES.get(mes_text)
                year = year_by_month.get(mes_num, default_year) if mes_num else default_year
                if dia and mes_num:
                    fecha = f"{year}-{mes_num:02d}-{dia:02d}"

            # Location: "Valencia, Alcántera de Xúquer"
            lloc_el = item.select_one("span.lloc")
            provincia = ""
            ciudad = ""
            if lloc_el:
                parts = [p.strip() for p in lloc_el.get_text(strip=True).split(",")]
                if len(parts) >= 2:
                    provincia = parts[0]   # First part is province/region in Runedia
                    ciudad = ", ".join(parts[1:])
                else:
                    provincia = parts[0]

            # Type and distance: first two spans inside the details block
            # Structure: <div><span>Asfalto</span><span>10000 m</span></div>
            detail_spans = []
            for div in item.select("div"):
                spans = div.find_all("span", recursive=False)
                if len(spans) >= 2 and not spans[0].get("class"):
                    detail_spans = spans
                    break

            distancia = detail_spans[1].get_text(strip=True) if len(detail_spans) > 1 else ""
            tipo = clasificar_tipo_carrera(nombre, distancia)

            if not nombre or not fecha:
                return None

            return {
                "nombre": nombre,
                "fecha": fecha,
                "provincia": provincia,
                "ciudad": ciudad,
                "tipo": tipo,
                "distancia": distancia,
                "precio": "",
                "url_info": url_info,
            }

        except Exception as e:
            self.log.debug(f"Error parseando item runedia: {e}")
            return None

    def _has_next_page(self, soup) -> bool:
        return bool(soup.select_one("div.fila-next-page a"))

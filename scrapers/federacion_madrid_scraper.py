"""
Scraper para la Federación de Atletismo de Madrid (FAM).

Web oficial: https://www.atletismomadrid.com/
Nota: el dominio fmaa.es redirige o es equivalente a atletismomadrid.com.

Estructura (verificada marzo 2026):
- URL calendario: https://www.atletismomadrid.com/index.php?option=com_content&view=article&id=3292&Itemid=111
- Filtros vía parámetros GET: temporada=YYYY, tipo=<tipo>
- Tipos disponibles: Ruta, Pista Cubierta, Pista Aire Libre, Campo a traves, Trail - Montaña, Marcha
- La tabla se renderiza con JavaScript (formulario con submit dinámico)  → se usa Playwright
- Columnas: Fecha prueba | Límite inscripción | Competición | Lugar | [regl.][insc.][resul.]
- Formato fecha: "DD.MM (X)" donde X = inicial del día de la semana
- Provincia siempre Madrid (competiciones de la federación madrileña)
- Cada evento puede tener enlace a reglamento e inscripción en atletismomadrid.com
"""
import re
from datetime import datetime
from typing import List, Optional

from .base_scraper import BaseScraper
from utils.validators import clasificar_tipo_carrera

try:
    from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeout
    PLAYWRIGHT_AVAILABLE = True
except ImportError:
    PLAYWRIGHT_AVAILABLE = False


# Tipos del calendario FAM y su mapeo al tipo normalizado del proyecto
TIPO_MAP = {
    "Ruta": "Ruta",
    "Pista Cubierta": "Pista",
    "Pista Aire Libre": "Pista",
    "Campo a traves": "Cross",
    "Campo a través": "Cross",
    "Trail - Montaña": "Trail",
    "Marcha": "Ruta",   # Marcha atlética → se trata como Ruta (no es cycling)
}

# Tipos a raspar (excluimos Marcha si se quiere; los incluimos todos por ahora)
TIPOS_A_RASPAR = list(TIPO_MAP.keys())

CALENDAR_URL = (
    "https://www.atletismomadrid.com/"
    "index.php?option=com_content&view=article&id=3292&Itemid=111"
)


class FederacionMadridScraper(BaseScraper):
    """
    Scraper para el calendario de competiciones de la
    Federación de Atletismo de Madrid (atletismomadrid.com).

    Usa Playwright porque la tabla de competiciones se genera
    mediante JavaScript (submit de formulario dinámico).
    """

    source_name = "federacion_madrid"
    base_url = "https://www.atletismomadrid.com"

    def scrape(self) -> List[dict]:
        if not PLAYWRIGHT_AVAILABLE:
            self.log.error(
                "Playwright no está instalado. "
                "Instálalo con: pip install playwright && playwright install chromium"
            )
            return []

        temporada = datetime.now().year
        carreras = []

        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True)
            page = browser.new_page()
            page.set_extra_http_headers({
                "Accept-Language": "es-ES,es;q=0.9",
            })

            for tipo_fam in TIPOS_A_RASPAR:
                url = f"{CALENDAR_URL}&temporada={temporada}&tipo={tipo_fam}"
                self.log.debug(f"Fetching: {url}")
                try:
                    page.goto(url, timeout=30_000, wait_until="networkidle")
                    page_carreras = self._parse_table(page, tipo_fam)
                    self.log.debug(
                        f"  tipo={tipo_fam!r}: {len(page_carreras)} carreras"
                    )
                    carreras.extend(page_carreras)
                except PlaywrightTimeout:
                    self.log.warning(f"Timeout cargando tipo={tipo_fam!r}, URL: {url}")
                except Exception as e:
                    self.log.error(f"Error scraping tipo={tipo_fam!r}: {e}")

            browser.close()

        self.log.info(
            f"federacion_madrid: {len(carreras)} carreras extraídas (temporada {temporada})"
        )
        return carreras

    def _parse_table(self, page, tipo_fam: str) -> List[dict]:
        """Parse the competition table from a loaded Playwright page."""
        carreras = []
        tipo_normalizado = TIPO_MAP.get(tipo_fam, "Ruta")

        # La tabla tiene filas con celdas: fecha, limite, nombre, lugar, links
        rows = page.query_selector_all("table tr")
        for row in rows:
            cells = row.query_selector_all("td")
            if len(cells) < 3:
                continue

            carrera = self._parse_row(cells, tipo_normalizado)
            if carrera:
                carreras.append(carrera)

        return carreras

    def _parse_row(self, cells, tipo_normalizado: str) -> Optional[dict]:
        """Extract a single competition from a table row's cells."""
        try:
            # Celda 0: fecha "DD.MM (X)" o "DD.MM-DD.MM (X)"
            fecha_raw = cells[0].inner_text().strip()
            fecha = self._parse_fecha(fecha_raw)
            if not fecha:
                return None

            # Celda 2 (o 1 si no hay límite): nombre del evento con posible enlace
            # Intentamos celda índice 2 primero (fecha | limite | nombre | lugar)
            nombre_cell_idx = 2 if len(cells) >= 4 else 1
            nombre_el = cells[nombre_cell_idx]
            nombre = nombre_el.inner_text().strip()
            if not nombre or len(nombre) < 3:
                return None

            # URL del evento (enlace en el nombre o en regl./insc.)
            url_info = ""
            link = nombre_el.query_selector("a[href]")
            if link:
                href = link.get_attribute("href") or ""
                url_info = href if href.startswith("http") else f"{self.base_url}/{href.lstrip('/')}"

            # Si no hay link en el nombre, buscar en celdas posteriores (regl., insc.)
            if not url_info:
                for i in range(nombre_cell_idx + 1, len(cells)):
                    a = cells[i].query_selector("a[href]")
                    if a:
                        href = a.get_attribute("href") or ""
                        url_info = href if href.startswith("http") else f"{self.base_url}/{href.lstrip('/')}"
                        break

            # Celda de lugar/ciudad
            lugar_idx = nombre_cell_idx + 1
            ciudad = ""
            if lugar_idx < len(cells):
                ciudad = cells[lugar_idx].inner_text().strip()

            # Tipo: refinar por nombre si es posible
            tipo_final = clasificar_tipo_carrera(nombre) or tipo_normalizado

            return {
                "nombre": nombre,
                "fecha": fecha,
                "provincia": "Madrid",
                "ciudad": ciudad,
                "tipo": tipo_final,
                "distancia": self._extraer_distancia(nombre),
                "url_info": url_info,
            }
        except Exception as e:
            self.log.debug(f"Error parseando fila FAM: {e}")
            return None

    def _parse_fecha(self, raw: str) -> Optional[str]:
        """
        Convierte "DD.MM (X)" o "DD.MM-DD.MM (X)" a "DD/MM/YYYY".
        Usa el año actual como temporada.
        """
        if not raw:
            return None
        # Extraer el primer DD.MM del string
        m = re.search(r"(\d{1,2})\.(\d{1,2})", raw)
        if not m:
            return None
        day, month = int(m.group(1)), int(m.group(2))
        year = datetime.now().year
        try:
            return f"{day:02d}/{month:02d}/{year}"
        except ValueError:
            return None

    def _extraer_distancia(self, nombre: str) -> str:
        """Intenta extraer distancia mencionada en el nombre (ej: '10 k', '42K')."""
        m = re.search(r"(\d+[\.,]?\d*)\s*k(?:m|ilómetros?)?\b", nombre, re.IGNORECASE)
        if m:
            return f"{m.group(1)} km"
        return ""

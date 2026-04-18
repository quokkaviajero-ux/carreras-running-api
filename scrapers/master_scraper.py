"""
MasterScraper: orquesta todos los scrapers individuales,
deduplica, valida, e inserta en Supabase por lotes.
"""
import time
from datetime import datetime
from typing import List

from .runedia_scraper import RunediaScraper
from .runnea_scraper import RunneaScraper
from .zonarunners_scraper import ZonaRunnersScraper
from .carrerasmontana_scraper import CarrerasMontanaScraper
from .sportmaniacs_scraper import SportmaniacsScraper
from .federacion_madrid_scraper import FederacionMadridScraper
from utils.logger import get_logger
from utils.deduplicator import Deduplicator
from utils.validators import validate_carrera, normalize_date, normalize_tipo, normalize_provincia
from config import settings


class MasterScraper:
    """
    Runs all scrapers in priority order, deduplicates, validates,
    and bulk-inserts into Supabase.
    """

    # Ordered by priority (Tier 1 first)
    SCRAPER_CLASSES = [
        RunediaScraper,
        RunneaScraper,
        ZonaRunnersScraper,
        CarrerasMontanaScraper,
        SportmaniacsScraper,
        FederacionMadridScraper,
    ]

    # Tipos de deporte que no son running y deben descartarse
    TIPOS_EXCLUIDOS = {"MTB", "Duatlón", "Triatlón"}

    def __init__(self, db_client=None):
        self.log = get_logger("MasterScraper")
        self.deduplicator = Deduplicator()
        self.db = db_client  # SupabaseClient instance or None (dry-run)

    def run(self) -> dict:
        """Execute all scrapers and return a summary report."""
        start_time = time.time()
        report = {
            "started_at": datetime.utcnow().isoformat(),
            "scrapers": {},
            "total_scraped": 0,
            "total_filtradas": 0,
            "total_valid": 0,
            "total_duplicates": 0,
            "total_inserted": 0,
            "total_errors": 0,
            "elapsed_seconds": 0,
        }

        all_carreras: List[dict] = []

        # Phase 1: Scrape all sources
        for scraper_cls in self.SCRAPER_CLASSES:
            scraper = scraper_cls()
            scraper_name = scraper.source_name
            self.log.info(f"=== Ejecutando {scraper_name} ===")

            try:
                carreras = scraper.run()
                report["scrapers"][scraper_name] = {
                    "scraped": len(carreras),
                    "status": "ok",
                }
                all_carreras.extend(carreras)
            except Exception as e:
                self.log.error(f"Scraper {scraper_name} falló: {e}")
                report["scrapers"][scraper_name] = {
                    "scraped": 0,
                    "status": f"error: {e}",
                }

        report["total_scraped"] = len(all_carreras)
        self.log.info(f"Total scraped (con duplicados): {len(all_carreras)}")

        # Phase 1b: Filter non-running sports
        antes = len(all_carreras)
        all_carreras = [
            c for c in all_carreras
            if c.get("tipo") not in self.TIPOS_EXCLUIDOS
        ]
        filtradas = antes - len(all_carreras)
        if filtradas:
            self.log.info(f"Filtradas {filtradas} carreras de MTB/Duatlón/Triatlón")
        report["total_filtradas"] = filtradas

        # Phase 2: Validate and deduplicate
        valid_carreras = []
        validation_errors = 0

        for carrera in all_carreras:
            is_valid, errors = validate_carrera(carrera)
            if not is_valid:
                validation_errors += 1
                self.log.debug(f"Inválida: {errors} | {carrera.get('nombre', '?')}")
                continue

            is_new = self.deduplicator.add(carrera)
            if is_new:
                valid_carreras.append(carrera)

        duplicates = len(all_carreras) - validation_errors - len(valid_carreras)
        report["total_valid"] = len(valid_carreras)
        report["total_duplicates"] = duplicates
        report["total_errors"] = validation_errors

        self.log.info(
            f"Válidas: {len(valid_carreras)} | "
            f"Duplicados: {duplicates} | "
            f"Inválidas: {validation_errors}"
        )

        # Phase 3: Insert into database
        if self.db and valid_carreras:
            inserted = self._bulk_insert(valid_carreras)
            report["total_inserted"] = inserted
        else:
            if not self.db:
                self.log.warning("Modo dry-run: no se insertará en la base de datos")
            report["total_inserted"] = 0

        report["elapsed_seconds"] = round(time.time() - start_time, 1)
        report["finished_at"] = datetime.utcnow().isoformat()

        self._print_report(report)
        return report

    def _bulk_insert(self, carreras: List[dict]) -> int:
        """Insert in batches of SCRAPER_BATCH_SIZE. Returns count inserted."""
        batch_size = settings.scraper_batch_size
        inserted = 0

        for i in range(0, len(carreras), batch_size):
            batch = carreras[i: i + batch_size]
            try:
                count = self.db.upsert_carreras(batch)
                inserted += count
                self.log.info(f"Batch {i // batch_size + 1}: {count} filas upserted")
            except Exception as e:
                self.log.error(f"Error en batch {i // batch_size + 1}: {e}")

        return inserted

    def _print_report(self, report: dict):
        self.log.info("=" * 60)
        self.log.info("REPORTE FINAL DE EJECUCIÓN")
        self.log.info("=" * 60)
        self.log.info(f"  Inicio:           {report['started_at']}")
        self.log.info(f"  Fin:              {report.get('finished_at', '-')}")
        self.log.info(f"  Tiempo total:     {report['elapsed_seconds']}s")
        self.log.info(f"  Total scraped:    {report['total_scraped']}")
        self.log.info(f"  Filtradas (MTB/Duatlón/Triatlón): {report['total_filtradas']}")
        self.log.info(f"  Total válidas:    {report['total_valid']}")
        self.log.info(f"  Duplicados:       {report['total_duplicates']}")
        self.log.info(f"  Inválidas:        {report['total_errors']}")
        self.log.info(f"  Insertadas en DB: {report['total_inserted']}")
        self.log.info("-" * 60)
        for name, data in report["scrapers"].items():
            self.log.info(f"  [{name}] scraped={data['scraped']} status={data['status']}")
        self.log.info("=" * 60)

#!/usr/bin/env python3
"""
Punto de entrada principal del scraper.
Uso:
    python run_scraper.py              # Ejecutar scraper completo
    python run_scraper.py --dry-run    # Sin insertar en BD
    python run_scraper.py --api        # Iniciar solo la API
    python run_scraper.py --source runedia  # Ejecutar un scraper específico
"""
import argparse
import sys
import os

sys.path.insert(0, os.path.dirname(__file__))

from dotenv import load_dotenv
load_dotenv()

from utils.logger import get_logger

log = get_logger("main")


def run_scraper(dry_run: bool = False, source: str = None):
    from scrapers.master_scraper import MasterScraper
    from scrapers import (
        RunediaScraper, RunneaScraper, ZonaRunnersScraper,
        CarrerasMontanaScraper, SportmaniacsScraper, ClubRunningScraper,
    )

    db = None
    if not dry_run:
        try:
            from database.supabase_client import SupabaseClient
            db = SupabaseClient()
        except Exception as e:
            log.error(f"No se pudo conectar a Supabase: {e}")
            log.warning("Continuando en modo dry-run")

    if source:
        scraper_map = {
            "runedia": RunediaScraper,
            "runnea": RunneaScraper,
            "zonarunners": ZonaRunnersScraper,
            "carrerasdemontana": CarrerasMontanaScraper,
            "sportmaniacs": SportmaniacsScraper,
            "clubrunning": ClubRunningScraper,
        }
        cls = scraper_map.get(source.lower())
        if not cls:
            log.error(f"Scraper '{source}' desconocido. Opciones: {list(scraper_map.keys())}")
            sys.exit(1)
        scraper = cls()
        results = scraper.run()
        log.info(f"Scraper '{source}': {len(results)} carreras")
        if db and results:
            master = MasterScraper(db)
            inserted = master._bulk_insert(results)
            log.info(f"Insertadas: {inserted}")
        return

    master = MasterScraper(db_client=db)
    report = master.run()
    sys.exit(0 if report["total_valid"] > 0 else 1)


def run_api():
    import uvicorn
    from config import settings
    uvicorn.run(
        "api.main:app",
        host="0.0.0.0",
        port=settings.api_port,
        reload=(settings.environment == "development"),
        log_level=settings.log_level.lower(),
    )


def main():
    parser = argparse.ArgumentParser(description="Carreras Running España - Scraper & API")
    parser.add_argument("--dry-run", action="store_true", help="No insertar en BD")
    parser.add_argument("--api", action="store_true", help="Iniciar la API REST")
    parser.add_argument("--source", type=str, help="Ejecutar solo un scraper específico")
    args = parser.parse_args()

    if args.api:
        run_api()
    else:
        run_scraper(dry_run=args.dry_run, source=args.source)


if __name__ == "__main__":
    main()
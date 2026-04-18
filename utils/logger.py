import sys
from pathlib import Path
from loguru import logger


def get_logger(name: str):
    """Configure and return a loguru logger for the given module name."""
    log_dir = Path("logs")
    log_dir.mkdir(exist_ok=True)

    logger.remove()

    logger.add(
        sys.stdout,
        format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level: <8}</level> | <cyan>{extra[name]}</cyan> | {message}",
        level="INFO",
        colorize=True,
    )

    logger.add(
        log_dir / "scraper_{time:YYYY-MM-DD}.log",
        format="{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {extra[name]} | {message}",
        level="DEBUG",
        rotation="00:00",
        retention="30 days",
        compression="zip",
    )

    logger.add(
        log_dir / "errors.log",
        format="{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {extra[name]} | {message}",
        level="ERROR",
        rotation="10 MB",
        retention="90 days",
    )

    return logger.bind(name=name)

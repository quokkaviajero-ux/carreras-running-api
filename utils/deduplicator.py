import re
import unicodedata
from typing import List


def _normalize_key(text: str) -> str:
    """Lowercase, remove accents, collapse whitespace for fuzzy comparison."""
    if not text:
        return ""
    nfkd = unicodedata.normalize("NFKD", text)
    ascii_str = nfkd.encode("ascii", "ignore").decode("ascii")
    return re.sub(r"\s+", " ", ascii_str.lower().strip())


class Deduplicator:
    """
    In-memory deduplication for scraped carreras.
    Primary key: (nombre_normalized, fecha, provincia_normalized).
    Keeps the entry from the highest-priority source (first seen).
    """

    def __init__(self):
        self._seen: dict[tuple, dict] = {}

    def _make_key(self, carrera: dict) -> tuple:
        nombre = _normalize_key(carrera.get("nombre", ""))
        fecha = str(carrera.get("fecha", ""))
        provincia = _normalize_key(carrera.get("provincia", ""))
        return (nombre, fecha, provincia)

    def add(self, carrera: dict) -> bool:
        """Add a carrera. Returns True if it was new, False if duplicate."""
        key = self._make_key(carrera)
        if key in self._seen:
            return False
        self._seen[key] = carrera
        return True

    def deduplicate(self, carreras: List[dict]) -> List[dict]:
        """Filter a list, keeping only unique entries (first occurrence wins)."""
        unique = []
        for c in carreras:
            if self.add(c):
                unique.append(c)
        return unique

    @property
    def count(self) -> int:
        return len(self._seen)

    def reset(self):
        self._seen.clear()

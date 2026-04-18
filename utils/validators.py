from datetime import date, datetime
from typing import Optional
import re
import unicodedata
import logging

logger = logging.getLogger(__name__)

VALID_TIPOS = {
    "Ruta", "Trail", "Cross", "Ultra Trail", "Maratón", "Media Maratón",
    "Pista", "MTB", "Duatlón", "Triatlón", "Otro",
}

PROVINCIAS_ESPANA = {
    "álava", "albacete", "alicante", "almería", "asturias", "ávila", "badajoz",
    "barcelona", "burgos", "cáceres", "cádiz", "cantabria", "castellón", "ciudad real",
    "córdoba", "cuenca", "girona", "granada", "guadalajara", "guipúzcoa", "huelva",
    "huesca", "illes balears", "jaén", "la rioja", "las palmas", "león", "lleida",
    "lugo", "madrid", "málaga", "murcia", "navarra", "ourense", "palencia",
    "pontevedra", "salamanca", "santa cruz de tenerife", "segovia", "sevilla",
    "soria", "tarragona", "teruel", "toledo", "valencia", "valladolid", "vizcaya",
    "zamora", "zaragoza", "ceuta", "melilla",
}


def _strip_accents(text: str) -> str:
    """Remove diacritics for accent-insensitive keyword matching."""
    return "".join(
        c for c in unicodedata.normalize("NFD", text)
        if unicodedata.category(c) != "Mn"
    )


def _parse_distancia_m(distancia) -> Optional[float]:
    """Parse a distance string or number to metres. Returns None if unparseable."""
    if distancia is None:
        return None
    s = str(distancia).strip().lower().replace(",", ".")
    m = re.search(r"([\d.]+)\s*(km|k\b|m\b)?", s)
    if not m:
        return None
    try:
        num = float(m.group(1))
    except ValueError:
        return None
    unit = (m.group(2) or "").strip()
    if unit in ("km", "k"):
        return num * 1000
    elif unit == "m":
        return num
    else:
        # No explicit unit: >=100 → metres, <100 → kilometres
        return num if num >= 100 else num * 1000


def clasificar_tipo_carrera(nombre, distancia=None, desnivel=None) -> str:
    """
    Classify race type from name, distance, and elevation gain.
    Priority: nombre > distancia > desnivel.

    Returns one of: Trail, Cross, Ultra Trail, Maratón, Media Maratón, Pista,
                    MTB, Duatlón, Triatlón, Ruta.
    """
    nombre_raw = nombre or ""
    nombre_norm = _strip_accents(nombre_raw.lower())

    logger.debug("clasificar_tipo_carrera | raw=%r  normalizado=%r", nombre_raw, nombre_norm)

    # --- 1. Name-based keywords (accent-insensitive, case-insensitive via lower()) ---
    has_ultra     = bool(re.search(r"\bultra\b",                        nombre_norm, re.IGNORECASE))
    has_trail     = bool(re.search(r"\btrail\b|trailrunning",           nombre_norm, re.IGNORECASE))
    has_cross     = bool(re.search(r"\bcross\b",                        nombre_norm, re.IGNORECASE))
    has_maraton   = bool(re.search(r"maraton|marathon",                 nombre_norm, re.IGNORECASE))
    has_media     = bool(re.search(r"\bmedia\b|\bmedio\b|\bhalf\b"
                                   r"|\bmitja\b|\bmig\b",              nombre_norm, re.IGNORECASE))
    has_pista     = bool(re.search(r"\bpista\b|\batletismo\b|\bestadio\b", nombre_norm, re.IGNORECASE))
    has_mtb       = bool(re.search(r"\bbtt\b|\bmtb\b",                 nombre_norm, re.IGNORECASE))
    has_duatlon   = bool(re.search(r"\bduatlo[nh]\b|\bduathlon\b",     nombre_norm, re.IGNORECASE))
    has_triatlon  = bool(re.search(r"\btriatlo[nh]\b|\btriathlon\b",   nombre_norm, re.IGNORECASE))

    logger.debug(
        "  flags: ultra=%s trail=%s cross=%s maraton=%s media=%s "
        "pista=%s mtb=%s duatlon=%s triatlon=%s",
        has_ultra, has_trail, has_cross, has_maraton, has_media,
        has_pista, has_mtb, has_duatlon, has_triatlon,
    )

    if has_ultra:
        tipo_nombre = "Ultra Trail"
    elif has_triatlon:
        tipo_nombre = "Triatlón"
    elif has_duatlon:
        tipo_nombre = "Duatlón"
    elif has_mtb:
        tipo_nombre = "MTB"
    elif has_trail:
        tipo_nombre = "Trail"
    elif has_cross:
        tipo_nombre = "Cross"
    elif has_pista:
        tipo_nombre = "Pista"
    elif has_media and has_maraton:
        tipo_nombre = "Media Maratón"
    elif has_media:
        # "mitja" / "mig" / "half" sin "maratón" explícito → Media Maratón igualmente
        tipo_nombre = "Media Maratón"
    elif has_maraton:
        tipo_nombre = "Maratón"
    else:
        tipo_nombre = None

    logger.debug("  tipo_nombre=%r", tipo_nombre)

    if tipo_nombre:
        return tipo_nombre

    # --- 2. Distance-based refinement ---
    dist_m = _parse_distancia_m(distancia)
    tipo_dist = None

    if dist_m is not None:
        if dist_m > 42000:
            tipo_dist = "Ultra Trail"
        elif 40000 <= dist_m <= 44000:
            tipo_dist = "Maratón"
        elif 20000 <= dist_m <= 22000:
            tipo_dist = "Media Maratón"

    if tipo_dist:
        return tipo_dist

    # --- 3. Desnivel-based refinement ---
    try:
        desnivel_m = float(desnivel) if desnivel is not None else None
    except (ValueError, TypeError):
        desnivel_m = None

    if desnivel_m and desnivel_m > 500:
        return "Trail"

    return "Ruta"


def normalize_provincia(provincia: str) -> str:
    """Normalize province name to standard form."""
    if not provincia:
        return provincia
    clean = provincia.strip().lower()
    # Common aliases
    aliases = {
        "islas baleares": "illes balears",
        "baleares": "illes balears",
        "bizkaia": "vizcaya",
        "gipuzkoa": "guipúzcoa",
        "araba": "álava",
        "a coruña": "la coruña",
        "coruña": "la coruña",
    }
    return aliases.get(clean, clean).title()


def normalize_tipo(tipo: str) -> str:
    """Map raw race type to valid enum value."""
    if not tipo:
        return "Otro"
    t = tipo.strip().lower()
    mapping = {
        "ruta": "Ruta",
        "carrera popular": "Ruta",
        "popular": "Ruta",
        "trail": "Trail",
        "trail running": "Trail",
        "cross": "Cross",
        "cross country": "Cross",
        "ultra trail": "Ultra Trail",
        "ultratrail": "Ultra Trail",
        "ultra": "Ultra Trail",
        "ultramaraton": "Ultra Trail",
        "maratón": "Maratón",
        "maraton": "Maratón",
        "marathon": "Maratón",
        "media maratón": "Media Maratón",
        "media maraton": "Media Maratón",
        "half marathon": "Media Maratón",
        "semi maratón": "Media Maratón",
        "mitja marató": "Media Maratón",
        "mitja marathon": "Media Maratón",
        "btt": "MTB",
        "mtb": "MTB",
        "mountain bike": "MTB",
        "duatlon": "Duatlón",
        "duatlón": "Duatlón",
        "duathlon": "Duatlón",
        "triatlon": "Triatlón",
        "triatlón": "Triatlón",
        "triathlon": "Triatlón",
    }
    return mapping.get(t, "Otro")


def normalize_date(raw: str) -> Optional[str]:
    """Parse various date formats and return ISO YYYY-MM-DD string or None."""
    if not raw:
        return None
    raw = raw.strip()

    formats = [
        "%Y-%m-%d",
        "%d/%m/%Y",
        "%d-%m-%Y",
        "%d %B %Y",
        "%d %b %Y",
        "%B %d, %Y",
    ]

    # Spanish month names
    months_es = {
        "enero": "January", "febrero": "February", "marzo": "March",
        "abril": "April", "mayo": "May", "junio": "June",
        "julio": "July", "agosto": "August", "septiembre": "September",
        "octubre": "October", "noviembre": "November", "diciembre": "December",
        "ene": "Jan", "feb": "Feb", "mar": "Mar", "abr": "Apr",
        "may": "May", "jun": "Jun", "jul": "Jul", "ago": "Aug",
        "sep": "Sep", "oct": "Oct", "nov": "Nov", "dic": "Dec",
    }
    normalized = raw.lower()
    for es, en in months_es.items():
        normalized = normalized.replace(es, en)

    for fmt in formats:
        try:
            return datetime.strptime(normalized, fmt).date().isoformat()
        except ValueError:
            continue

    return None


def validate_carrera(data: dict) -> tuple[bool, list[str]]:
    """
    Validate a carrera dict. Returns (is_valid, list_of_errors).
    Required fields: nombre, fecha, provincia, source_web.
    """
    errors = []

    nombre = (data.get("nombre") or "").strip()
    if not nombre or len(nombre) < 3:
        errors.append("nombre: vacío o demasiado corto")

    fecha_raw = data.get("fecha")
    if not fecha_raw:
        errors.append("fecha: falta")
    else:
        fecha_iso = normalize_date(str(fecha_raw))
        if not fecha_iso:
            errors.append(f"fecha: formato inválido '{fecha_raw}'")
        else:
            try:
                parsed = date.fromisoformat(fecha_iso)
                if parsed.year < 2020 or parsed.year > 2030:
                    errors.append(f"fecha: año fuera de rango ({parsed.year})")
            except ValueError:
                errors.append(f"fecha: valor inválido '{fecha_iso}'")

    provincia = (data.get("provincia") or "").strip()
    if not provincia:
        errors.append("provincia: falta")

    source_web = (data.get("source_web") or "").strip()
    if not source_web:
        errors.append("source_web: falta")

    return len(errors) == 0, errors

"""
Supabase client wrapper for carreras database operations.
Uses upsert to avoid duplicates on re-runs.
"""
from typing import List, Optional
from supabase import create_client, Client

from config import settings
from utils.logger import get_logger
from utils.validators import normalize_date, normalize_tipo, normalize_provincia

log = get_logger("SupabaseClient")

TABLE = "carreras"


class SupabaseClient:
    def __init__(self):
        self._client: Client = create_client(settings.supabase_url, settings.supabase_key)
        log.info("Supabase client inicializado")

    def upsert_carreras(self, carreras: List[dict]) -> int:
        clean = [self._prepare(c) for c in carreras]
        resp = (
            self._client.table(TABLE)
            .upsert(clean, on_conflict="url_info")
            .execute()
        )
        count = len(resp.data) if resp.data else 0
        log.debug(f"Upserted {count} carreras")
        return count

    def _prepare(self, raw: dict) -> dict:
        row = {}
        for k, v in raw.items():
            if v is None or v == "":
                continue
            row[k] = v

        if row.get("fecha"):
            row["fecha"] = normalize_date(str(row["fecha"])) or row["fecha"]
        if row.get("tipo"):
            row["tipo"] = normalize_tipo(row["tipo"])
        if row.get("provincia"):
            row["provincia"] = normalize_provincia(row["provincia"])

        allowed = {
            "id", "nombre", "fecha", "provincia", "source_web",
            "ciudad", "tipo", "distancia", "precio", "url_info",
            "hora_salida", "ubicacion_exacta", "desnivel", "plazas",
            "plazas_disponibles", "organizador", "federada", "url_inscripcion",
            "descripcion", "premios", "destacada", "imagen_url",
        }
        return {k: v for k, v in row.items() if k in allowed}

    def get_carreras(
        self,
        provincia: Optional[str] = None,
        tipo: Optional[str] = None,
        fecha_desde: Optional[str] = None,
        fecha_hasta: Optional[str] = None,
        search: Optional[str] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[List[dict], int]:
        query = self._client.table(TABLE).select("*", count="exact")

        if provincia:
            query = query.ilike("provincia", f"%{provincia}%")
        if tipo:
            query = query.eq("tipo", tipo)
        if fecha_desde:
            query = query.gte("fecha", fecha_desde)
        if fecha_hasta:
            query = query.lte("fecha", fecha_hasta)
        if search:
            query = query.ilike("nombre", f"%{search}%")

        query = query.order("fecha", desc=False).range(offset, offset + limit - 1)
        resp = query.execute()
        return resp.data or [], resp.count or 0

    def get_carrera_by_id(self, carrera_id: str) -> Optional[dict]:
        resp = self._client.table(TABLE).select("*").eq("id", carrera_id).single().execute()
        return resp.data

    def get_provincias(self) -> List[dict]:
        resp = self._client.from_("stats_provincia").select("provincia,total").execute()
        return resp.data or []

    def get_stats(self) -> dict:
        from datetime import date
        today = date.today().isoformat()

        total_resp = self._client.table(TABLE).select("id", count="exact").execute()
        total = total_resp.count or 0

        futuras_resp = (
            self._client.table(TABLE)
            .select("id", count="exact")
            .gte("fecha", today)
            .execute()
        )
        futuras = futuras_resp.count or 0

        tipo_resp = self._client.from_("stats_tipo").select("tipo,total").execute()
        por_tipo = {row["tipo"]: row["total"] for row in (tipo_resp.data or [])}

        prov_resp = self._client.from_("stats_provincia").select("provincia,total").execute()
        por_provincia = {row["provincia"]: row["total"] for row in (prov_resp.data or [])}

        source_resp = self._client.from_("stats_source").select("source_web,total,ultima_actualizacion").execute()
        por_fuente = {row["source_web"]: row["total"] for row in (source_resp.data or [])}
        ultima_actualizacion = max(
            (row["ultima_actualizacion"] for row in (source_resp.data or []) if row.get("ultima_actualizacion")),
            default=None,
        )

        return {
            "total": total,
            "futuras": futuras,
            "pasadas": total - futuras,
            "por_tipo": por_tipo,
            "por_provincia": por_provincia,
            "por_fuente": por_fuente,
            "ultima_actualizacion": ultima_actualizacion,
        }
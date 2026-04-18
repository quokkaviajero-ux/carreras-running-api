from datetime import date
from typing import Optional, List

from fastapi import APIRouter, HTTPException, Query, Depends
from pydantic import BaseModel

from database.supabase_client import SupabaseClient
from database.models import CarreraPublic

router = APIRouter()


def get_db() -> SupabaseClient:
    return SupabaseClient()


# ------------------------------------------------------------------
# Response models
# ------------------------------------------------------------------

class PaginatedCarreras(BaseModel):
    carreras: List[CarreraPublic]
    total: int
    page: int


class ProvinciaCount(BaseModel):
    provincia: str
    total: int


class StatsResponse(BaseModel):
    total: int
    futuras: int
    pasadas: int
    por_tipo: dict
    por_provincia: dict
    por_fuente: dict
    ultima_actualizacion: Optional[str] = None


class HealthResponse(BaseModel):
    status: str
    version: str = "1.0.0"


# ------------------------------------------------------------------
# Endpoints
# ------------------------------------------------------------------

@router.get("/health", response_model=HealthResponse, tags=["Sistema"])
def health():
    """Estado del servicio."""
    return {"status": "ok"}


@router.get("/carreras", response_model=PaginatedCarreras, tags=["Carreras"])
def list_carreras(
    provincia: Optional[str] = Query(None, description="Filtrar por provincia"),
    tipo: Optional[str] = Query(None, description="Filtrar por tipo: Ruta, Trail, Cross, etc."),
    fecha_desde: Optional[date] = Query(None, description="Fecha inicio (YYYY-MM-DD)"),
    fecha_hasta: Optional[date] = Query(None, description="Fecha fin (YYYY-MM-DD)"),
    search: Optional[str] = Query(None, description="Buscar por nombre"),
    limit: int = Query(50, ge=1, le=500, description="Número de resultados por página"),
    offset: int = Query(0, ge=0, description="Offset para paginación"),
    db: SupabaseClient = Depends(get_db),
):
    """
    Lista carreras con filtros opcionales. Ordenadas por fecha ascendente.
    El campo `page` indica la página actual (1-based).
    """
    data, total = db.get_carreras(
        provincia=provincia,
        tipo=tipo,
        fecha_desde=fecha_desde.isoformat() if fecha_desde else None,
        fecha_hasta=fecha_hasta.isoformat() if fecha_hasta else None,
        search=search,
        limit=limit,
        offset=offset,
    )

    carreras = []
    for c in data:
        try:
            carreras.append(CarreraPublic(**c))
        except Exception:
            pass

    page = (offset // limit) + 1 if limit > 0 else 1

    return PaginatedCarreras(carreras=carreras, total=total, page=page)


@router.get("/carreras/{carrera_id}", response_model=CarreraPublic, tags=["Carreras"])
def get_carrera(carrera_id: str, db: SupabaseClient = Depends(get_db)):
    """Obtiene una carrera por su ID."""
    carrera = db.get_carrera_by_id(carrera_id)
    if not carrera:
        raise HTTPException(status_code=404, detail="Carrera no encontrada")
    return CarreraPublic(**carrera)


@router.get("/provincias", response_model=List[ProvinciaCount], tags=["Filtros"])
def list_provincias(db: SupabaseClient = Depends(get_db)):
    """Lista todas las provincias con su número de carreras, ordenadas por total descendente."""
    return db.get_provincias()


@router.get("/stats", response_model=StatsResponse, tags=["Sistema"])
def get_stats(db: SupabaseClient = Depends(get_db)):
    """Estadísticas generales de la base de datos."""
    return db.get_stats()

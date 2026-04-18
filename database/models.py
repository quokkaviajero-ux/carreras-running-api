from datetime import date, time, datetime
from typing import Optional, Literal
from pydantic import BaseModel, Field, validator
import uuid

TipoCarrera = Literal["Ruta", "Trail", "Cross", "Ultra Trail", "Maratón", "Media Maratón", "Otro", "Pista"]


class Carrera(BaseModel):
    """Pydantic model matching the carreras table schema."""

    id: Optional[str] = Field(default_factory=lambda: str(uuid.uuid4()))
    nombre: str
    fecha: date
    provincia: str
    source_web: str

    ciudad: Optional[str] = None
    tipo: TipoCarrera = "Otro"
    distancia: Optional[str] = None
    precio: Optional[str] = None
    url_info: Optional[str] = None

    hora_salida: Optional[str] = None
    ubicacion_exacta: Optional[str] = None
    desnivel: Optional[str] = None
    plazas: Optional[str] = None
    plazas_disponibles: Optional[bool] = None
    organizador: Optional[str] = None
    federada: bool = False
    url_inscripcion: Optional[str] = None
    descripcion: Optional[str] = None
    premios: Optional[dict] = None
    destacada: bool = False
    imagen_url: Optional[str] = None

    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    class Config:
        json_encoders = {
            date: lambda v: v.isoformat(),
            datetime: lambda v: v.isoformat(),
        }

    def to_db_dict(self) -> dict:
        data = {}
        for field_name, value in self:
            if value is None:
                continue
            if isinstance(value, (date, datetime)):
                data[field_name] = value.isoformat()
            else:
                data[field_name] = value
        return data


class CarreraPublic(BaseModel):
    """Public-facing response model for the API."""
    id: str
    nombre: str
    fecha: date
    provincia: str
    ciudad: Optional[str] = None
    tipo: TipoCarrera
    distancia: Optional[str] = None
    precio: Optional[str] = None
    url_info: Optional[str] = None
    source_web: str
    hora_salida: Optional[str] = None
    desnivel: Optional[str] = None
    plazas_disponibles: Optional[bool] = None
    federada: bool = False
    url_inscripcion: Optional[str] = None
    descripcion: Optional[str] = None
    imagen_url: Optional[str] = None
    destacada: bool = False

    class Config:
        json_encoders = {date: lambda v: v.isoformat()}
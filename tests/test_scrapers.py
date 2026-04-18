"""
Tests for validators, deduplicator, and scraper normalization.
These tests do NOT make real HTTP requests.
"""
import pytest
from unittest.mock import MagicMock, patch

from utils.validators import normalize_date, normalize_tipo, normalize_provincia, validate_carrera
from utils.deduplicator import Deduplicator


# ------------------------------------------------------------------
# normalize_date
# ------------------------------------------------------------------

class TestNormalizeDate:
    def test_iso_format(self):
        assert normalize_date("2024-05-15") == "2024-05-15"

    def test_slash_format(self):
        assert normalize_date("15/05/2024") == "2024-05-15"

    def test_dash_format(self):
        assert normalize_date("15-05-2024") == "2024-05-15"

    def test_spanish_month(self):
        result = normalize_date("15 mayo 2024")
        assert result == "2024-05-15"

    def test_empty(self):
        assert normalize_date("") is None
        assert normalize_date(None) is None

    def test_invalid(self):
        assert normalize_date("no-es-fecha") is None


# ------------------------------------------------------------------
# normalize_tipo
# ------------------------------------------------------------------

class TestNormalizeTipo:
    def test_trail(self):
        assert normalize_tipo("trail running") == "Trail"
        assert normalize_tipo("Trail") == "Trail"

    def test_maraton(self):
        assert normalize_tipo("maratón") == "Maratón"
        assert normalize_tipo("marathon") == "Maratón"

    def test_media_maraton(self):
        assert normalize_tipo("media maratón") == "Media Maratón"
        assert normalize_tipo("half marathon") == "Media Maratón"

    def test_unknown(self):
        assert normalize_tipo("carrera desconocida") == "Otro"
        assert normalize_tipo("") == "Otro"

    def test_ruta(self):
        assert normalize_tipo("carrera popular") == "Ruta"
        assert normalize_tipo("ruta") == "Ruta"


# ------------------------------------------------------------------
# normalize_provincia
# ------------------------------------------------------------------

class TestNormalizeProvincia:
    def test_capitalization(self):
        assert normalize_provincia("madrid") == "Madrid"

    def test_alias_baleares(self):
        assert normalize_provincia("islas baleares") == "Illes Balears"

    def test_alias_bizkaia(self):
        assert normalize_provincia("bizkaia") == "Vizcaya"

    def test_empty(self):
        assert normalize_provincia("") == ""


# ------------------------------------------------------------------
# validate_carrera
# ------------------------------------------------------------------

class TestValidateCarrera:
    def _valid(self):
        return {
            "nombre": "Maratón de Madrid 2024",
            "fecha": "2024-04-21",
            "provincia": "Madrid",
            "source_web": "runedia",
        }

    def test_valid(self):
        ok, errors = validate_carrera(self._valid())
        assert ok is True
        assert errors == []

    def test_missing_nombre(self):
        data = self._valid()
        data["nombre"] = ""
        ok, errors = validate_carrera(data)
        assert ok is False
        assert any("nombre" in e for e in errors)

    def test_missing_fecha(self):
        data = self._valid()
        data["fecha"] = None
        ok, errors = validate_carrera(data)
        assert ok is False

    def test_missing_provincia(self):
        data = self._valid()
        data["provincia"] = ""
        ok, errors = validate_carrera(data)
        assert ok is False

    def test_invalid_fecha(self):
        data = self._valid()
        data["fecha"] = "no-es-fecha"
        ok, errors = validate_carrera(data)
        assert ok is False

    def test_future_year_out_of_range(self):
        data = self._valid()
        data["fecha"] = "2099-01-01"
        ok, errors = validate_carrera(data)
        assert ok is False


# ------------------------------------------------------------------
# Deduplicator
# ------------------------------------------------------------------

class TestDeduplicator:
    def _carrera(self, nombre="Carrera Test", fecha="2024-05-01", provincia="Madrid"):
        return {"nombre": nombre, "fecha": fecha, "provincia": provincia, "source_web": "test"}

    def test_first_add_is_new(self):
        d = Deduplicator()
        assert d.add(self._carrera()) is True

    def test_second_add_is_duplicate(self):
        d = Deduplicator()
        d.add(self._carrera())
        assert d.add(self._carrera()) is False

    def test_different_fecha_not_duplicate(self):
        d = Deduplicator()
        d.add(self._carrera(fecha="2024-05-01"))
        assert d.add(self._carrera(fecha="2024-06-01")) is True

    def test_accent_insensitive(self):
        d = Deduplicator()
        d.add(self._carrera(nombre="Maratón de Madrid"))
        # Same name without accent should be considered duplicate
        assert d.add(self._carrera(nombre="Maraton de Madrid")) is False

    def test_deduplicate_list(self):
        d = Deduplicator()
        carreras = [self._carrera() for _ in range(5)]
        result = d.deduplicate(carreras)
        assert len(result) == 1

    def test_count(self):
        d = Deduplicator()
        d.add(self._carrera(nombre="A"))
        d.add(self._carrera(nombre="B"))
        d.add(self._carrera(nombre="A"))  # duplicate
        assert d.count == 2

    def test_reset(self):
        d = Deduplicator()
        d.add(self._carrera())
        d.reset()
        assert d.count == 0
        assert d.add(self._carrera()) is True


# ------------------------------------------------------------------
# API Routes (with mocked DB)
# ------------------------------------------------------------------

class TestAPIRoutes:
    def test_health(self):
        from fastapi.testclient import TestClient
        from api.main import app
        client = TestClient(app)
        resp = client.get("/health")
        assert resp.status_code == 200
        assert resp.json()["status"] == "ok"

    def test_carreras_empty(self):
        from fastapi.testclient import TestClient
        from api.main import app
        from api.routes import get_db

        mock_db = MagicMock()
        mock_db.get_carreras.return_value = []

        app.dependency_overrides[get_db] = lambda: mock_db
        client = TestClient(app)

        resp = client.get("/carreras")
        assert resp.status_code == 200
        data = resp.json()
        assert data["data"] == []
        assert data["total"] == 0

        app.dependency_overrides.clear()

    def test_carrera_not_found(self):
        from fastapi.testclient import TestClient
        from api.main import app
        from api.routes import get_db

        mock_db = MagicMock()
        mock_db.get_carrera_by_id.return_value = None

        app.dependency_overrides[get_db] = lambda: mock_db
        client = TestClient(app)

        resp = client.get("/carreras/non-existent-id")
        assert resp.status_code == 404

        app.dependency_overrides.clear()

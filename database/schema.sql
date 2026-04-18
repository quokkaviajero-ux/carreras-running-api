-- ============================================================
-- Schema para carreras-running-scraper
-- Base de datos: Supabase (PostgreSQL)
-- ============================================================

-- Tipo enum para modalidad de carrera
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'tipo_carrera') THEN
        CREATE TYPE tipo_carrera AS ENUM (
            'Ruta',
            'Trail',
            'Cross',
            'Ultra Trail',
            'Maratón',
            'Media Maratón',
            'Otro'
        );
    END IF;
END $$;

-- Tabla principal de carreras
CREATE TABLE IF NOT EXISTS carreras (
    -- Identificador único
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    -- Campos obligatorios
    nombre          TEXT        NOT NULL,
    fecha           DATE        NOT NULL,
    provincia       TEXT        NOT NULL,
    source_web      TEXT        NOT NULL,

    -- Campos principales
    ciudad          TEXT,
    tipo            tipo_carrera NOT NULL DEFAULT 'Otro',
    distancia       TEXT,
    precio          TEXT,
    url_info        TEXT        UNIQUE,

    -- Campos opcionales
    hora_salida         TIME,
    ubicacion_exacta    TEXT,
    desnivel            TEXT,
    plazas              TEXT,
    plazas_disponibles  BOOLEAN,
    organizador         TEXT,
    federada            BOOLEAN     DEFAULT FALSE,
    url_inscripcion     TEXT,
    descripcion         TEXT,
    premios             JSONB,
    destacada           BOOLEAN     DEFAULT FALSE,
    imagen_url          TEXT,

    -- Auditoría
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Índices de rendimiento
CREATE INDEX IF NOT EXISTS idx_fecha     ON carreras (fecha);
CREATE INDEX IF NOT EXISTS idx_provincia ON carreras (provincia);
CREATE INDEX IF NOT EXISTS idx_tipo      ON carreras (tipo);
CREATE INDEX IF NOT EXISTS idx_source    ON carreras (source_web);

-- Índice compuesto para búsqueda de texto
CREATE INDEX IF NOT EXISTS idx_nombre_fts ON carreras USING GIN (to_tsvector('spanish', nombre));

-- Constraint de unicidad lógica (para upsert por deduplicación)
CREATE UNIQUE INDEX IF NOT EXISTS unique_carrera
    ON carreras (LOWER(nombre), fecha, LOWER(provincia));

-- Trigger para actualizar updated_at automáticamente
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS set_updated_at ON carreras;
CREATE TRIGGER set_updated_at
    BEFORE UPDATE ON carreras
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

-- Vista de estadísticas por provincia
CREATE OR REPLACE VIEW stats_provincia AS
SELECT
    provincia,
    COUNT(*)                              AS total,
    COUNT(*) FILTER (WHERE fecha >= CURRENT_DATE) AS futuras,
    MIN(fecha)                            AS primera_fecha,
    MAX(fecha)                            AS ultima_fecha
FROM carreras
GROUP BY provincia
ORDER BY total DESC;

-- Vista de estadísticas por tipo
CREATE OR REPLACE VIEW stats_tipo AS
SELECT
    tipo,
    COUNT(*) AS total,
    COUNT(*) FILTER (WHERE fecha >= CURRENT_DATE) AS futuras
FROM carreras
GROUP BY tipo
ORDER BY total DESC;

-- Vista de estadísticas por fuente
CREATE OR REPLACE VIEW stats_source AS
SELECT
    source_web,
    COUNT(*) AS total,
    MAX(created_at) AS ultima_actualizacion
FROM carreras
GROUP BY source_web
ORDER BY total DESC;

-- ============================================================
-- Row Level Security (RLS) - Supabase
-- ============================================================

-- Habilitar RLS
ALTER TABLE carreras ENABLE ROW LEVEL SECURITY;

-- Política de lectura pública (anon key puede leer)
DROP POLICY IF EXISTS "Public read access" ON carreras;
CREATE POLICY "Public read access"
    ON carreras FOR SELECT
    USING (true);

-- Política de escritura solo para service_role
DROP POLICY IF EXISTS "Service role write access" ON carreras;
CREATE POLICY "Service role write access"
    ON carreras FOR ALL
    USING (auth.role() = 'service_role');

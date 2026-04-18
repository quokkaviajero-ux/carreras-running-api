# Carreras Running España — Web Scraper

Sistema de scraping 24/7 para el calendario de carreras de running en España.
Recopila datos de 5 fuentes, los normaliza, deduplica e inserta en Supabase.
Expone una API REST con FastAPI.

## Fuentes

| Fuente | Tier | Descripción |
|--------|------|-------------|
| Runedia | 1 | 163.000+ carreras, mayor base de datos nacional |
| Runnea | 1 | Calendario mensual filtrable por provincia |
| Zona Runners | 1 | Listado por comunidad autónoma |
| Carreras de Montaña | 2 | Especializado en Trail/montaña |
| Sportmaniacs | 2 | Plataforma de inscripciones y eventos |

## Inicio rápido

```bash
# 1. Instalar dependencias
pip install -r requirements.txt
playwright install chromium

# 2. Configurar variables de entorno
cp .env.example .env
# Editar .env con tus credenciales de Supabase

# 3. Crear tablas en Supabase
# Copiar y ejecutar database/schema.sql en el SQL Editor de Supabase

# 4. Ejecutar scraper
python run_scraper.py

# 5. Iniciar API
python run_scraper.py --api
```

## Comandos

```bash
# Scraper completo (todas las fuentes)
python run_scraper.py

# Dry-run (sin insertar en BD)
python run_scraper.py --dry-run

# Un solo scraper
python run_scraper.py --source runedia
python run_scraper.py --source runnea
python run_scraper.py --source zonarunners
python run_scraper.py --source carrerasdemontana
python run_scraper.py --source sportmaniacs

# Iniciar API REST
python run_scraper.py --api

# Ejecutar tests
pytest tests/ -v
```

## API Endpoints

| Método | Ruta | Descripción |
|--------|------|-------------|
| GET | `/health` | Estado del servicio |
| GET | `/carreras` | Lista carreras (con filtros) |
| GET | `/carreras/{id}` | Detalle de una carrera |
| GET | `/provincias` | Lista de provincias disponibles |
| GET | `/stats` | Estadísticas generales |

### Parámetros de `/carreras`

| Parámetro | Tipo | Ejemplo |
|-----------|------|---------|
| `provincia` | string | `Madrid` |
| `tipo` | string | `Trail` |
| `fecha_desde` | date | `2024-04-01` |
| `fecha_hasta` | date | `2024-12-31` |
| `search` | string | `maratón` |
| `limit` | int | `50` (max 500) |
| `offset` | int | `0` |

## Despliegue en Railway

1. Hacer fork / push del proyecto a GitHub
2. Crear nuevo proyecto en [Railway](https://railway.app)
3. Conectar el repositorio
4. Configurar variables de entorno:
   - `SUPABASE_URL`
   - `SUPABASE_KEY`
   - `ENVIRONMENT=production`
5. Configurar Cron Job en Railway: `0 3 * * *` → `python run_scraper.py`
6. El servicio API se inicia automáticamente con el `Dockerfile`

## Estructura

```
carreras-running-scraper/
├── scrapers/          # Scrapers individuales + orquestador
├── database/          # Modelos, schema SQL, cliente Supabase
├── api/               # FastAPI routes
├── utils/             # Logger, validators, deduplicator
├── config/            # Settings con pydantic-settings
├── tests/             # Tests unitarios
├── run_scraper.py     # Punto de entrada
└── Dockerfile
```

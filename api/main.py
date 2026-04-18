import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .routes import router
from utils.logger import get_logger

log = get_logger("API")

app = FastAPI(
    title="Carreras Running España API",
    description="API para consultar el calendario de carreras de running en España.",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["GET"],
    allow_headers=["*"],
)

app.include_router(router)


@app.on_event("startup")
async def startup():
    log.info("API iniciada")


@app.on_event("shutdown")
async def shutdown():
    log.info("API detenida")


if __name__ == "__main__":
    from config import settings

    uvicorn.run(
        "api.main:app",
        host="0.0.0.0",
        port=settings.api_port,
        reload=settings.environment == "development",
    )

"""FastAPI application exposing the shared local evidence services."""
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from api.routes.drugs import router as drugs_router
from api.routes.pharmacogenomics import router as pgx_router
from api.routes.prediction import router as prediction_router
from src.genoscript.config import APP_NAME, APP_VERSION
from src.data.manifest import ManifestError
from src.data.tabular import TabularDataError

app = FastAPI(
    title=APP_NAME,
    version=APP_VERSION,
    description="ClinPGx evidence lookup demonstration; clinician review required.",
)
app.include_router(drugs_router, prefix="/api/v1")
app.include_router(pgx_router, prefix="/api/v1")
app.include_router(prediction_router, prefix="/api/v1")


@app.get("/health", tags=["system"])
def health() -> dict[str, str]:
    return {"status": "ok", "service": APP_NAME, "version": APP_VERSION}


@app.exception_handler(FileNotFoundError)
@app.exception_handler(ManifestError)
@app.exception_handler(TabularDataError)
def data_unavailable(_request: Request, exc: Exception):
    return JSONResponse(status_code=503, content={
        "detail": "Local ClinPGx data is unavailable or failed integrity validation.",
        "error_type": type(exc).__name__,
    })

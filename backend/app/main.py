"""SLEEVE AI — FastAPI application entrypoint."""
import logging

import httpx
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException

from app import __version__
from app.api.routes import router
from app.core.config import Settings, get_settings
from app.core.db import init_db
from app.core.errors import AppError
from app.services.roboflow import RoboflowClient

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
# httpx logs full request URLs at INFO, which would include the api_key query param.
logging.getLogger("httpx").setLevel(logging.WARNING)
log = logging.getLogger("sleeve_ai")


def create_app(settings: Settings | None = None,
               transport: httpx.BaseTransport | None = None) -> FastAPI:
    settings = settings or get_settings()
    app = FastAPI(title="SLEEVE AI API", version=__version__)
    app.state.settings = settings
    app.state.roboflow = RoboflowClient(settings, transport=transport)
    if settings.provider == "local":
        from app.services.local_model import LocalClassifier
        app.state.classifier = LocalClassifier(settings.local_model_path, settings.local_model_threads)
    else:
        app.state.classifier = app.state.roboflow

    settings.uploads_dir.mkdir(parents=True, exist_ok=True)
    init_db(settings.db_path)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["GET", "POST", "DELETE"],
        allow_headers=["*"],
    )

    @app.exception_handler(AppError)
    async def app_error_handler(_: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(status_code=exc.status_code,
                            content={"error": {"code": exc.code, "message": exc.message}})

    @app.exception_handler(RequestValidationError)
    async def validation_handler(_: Request, exc: RequestValidationError) -> JSONResponse:
        first = exc.errors()[0] if exc.errors() else {}
        field = ".".join(str(p) for p in first.get("loc", []) if p != "body")
        return JSONResponse(status_code=422, content={"error": {
            "code": "validation_error",
            "message": f"{field or 'request'}: {first.get('msg', 'invalid input')}"}})

    dist = settings.frontend_dist
    index_html = dist / "index.html"

    @app.exception_handler(StarletteHTTPException)
    async def http_handler(request: Request, exc: StarletteHTTPException):
        # Single-process mode: unknown non-API GETs are client-side routes -> serve the SPA shell.
        if (exc.status_code == 404 and request.method == "GET" and index_html.is_file()
                and not request.url.path.startswith("/api")):
            return FileResponse(index_html)
        return JSONResponse(status_code=exc.status_code,
                            content={"error": {"code": "http_error", "message": str(exc.detail)}})

    @app.exception_handler(Exception)
    async def unhandled(_: Request, exc: Exception) -> JSONResponse:
        log.exception("Unhandled error: %s", type(exc).__name__)
        return JSONResponse(status_code=500, content={"error": {
            "code": "internal_error", "message": "Unexpected server error."}})

    app.include_router(router)
    if index_html.is_file():
        # Serve the built React app (frontend/dist) so no Node.js / Vite is needed to run SLEEVE AI.
        app.mount("/", StaticFiles(directory=dist, html=True), name="frontend")
        log.info("Serving frontend from %s", dist)
    missing = settings.missing_config()
    if missing:
        log.warning("Inference (%s) not configured; missing: %s", settings.provider, ", ".join(missing))
    elif settings.provider == "local":
        log.info("Inference provider: local ONNX model %s", settings.local_model_path.name)
    else:
        log.info("Inference provider: Roboflow %s/%s v%s", settings.roboflow_workspace,
                 settings.roboflow_project, settings.roboflow_model_version)
    return app


app = create_app()

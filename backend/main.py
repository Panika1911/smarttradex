"""SmartTradeX FastAPI application.

Run:  uvicorn main:app --reload      (API + Swagger docs at http://localhost:8000/docs)
"""
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api import routes_core, routes_user
from app.core.config import get_settings
from app.core.database import init_db
from app.ml import trend_model

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
settings = get_settings()


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    import seed
    seed.main(train_only=True)  # makes sure stocks + demo account exist; trains the model only if missing
    model, _meta = trend_model.load()
    if model is not None and settings.DATA_MODE.upper() == "API" and "DEMO" in (_meta or {}).get("dataset_version", ""):
        # model was trained (partly) on demo data although live data is enabled -> retrain in the background
        import threading

        def _retrain():
            try:
                seed.train_model()
            except Exception as exc:  # keep the API running even if Yahoo is unreachable
                logging.getLogger("smarttradex").warning("background retrain failed: %s", exc)

        threading.Thread(target=_retrain, daemon=True).start()
    yield


app = FastAPI(
    lifespan=lifespan,
    title=settings.APP_NAME,
    version="1.0.0",
    description="AI-driven trading intelligence and paper-trading platform (academic prototype). "
                "Virtual funds only. All AI output is analysis, not financial advice.",
)
app.add_middleware(CORSMiddleware, allow_origins=[o.strip() for o in settings.CORS_ORIGINS.split(",") if o.strip()],
                   allow_origin_regex=settings.CORS_ORIGIN_REGEX or None, allow_credentials=True, allow_methods=["*"], allow_headers=["*"])


@app.middleware("http")
async def secure_headers(request: Request, call_next):
    resp = await call_next(request)
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["X-Frame-Options"] = "DENY"
    resp.headers["Referrer-Policy"] = "same-origin"
    return resp


@app.exception_handler(RuntimeError)
async def runtime_error(_: Request, exc: RuntimeError):
    return JSONResponse(status_code=503, content={"detail": str(exc)})


app.include_router(routes_core.router, prefix="/api")
app.include_router(routes_user.router, prefix="/api")


@app.get("/", include_in_schema=False)
def root():
    return {"name": settings.APP_NAME, "docs": "/docs", "health": "/api/health"}

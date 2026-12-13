"""
Web platform: JSON API (FastAPI, under /api, documentation at /docs) and web
interface (FastHTML, at /) in a single application.

Run from the repository root:

    python -m app                          # http://127.0.0.1:8000
    uvicorn app.main:app --host 0.0.0.0 --port 8000

Use a single uvicorn process: the simulations already run in their own
worker processes (PLATFORM_WORKERS), see app/settings.py.
"""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.responses import HTMLResponse

from app import settings
from app.api import router
from app.jobs import JobManager
from app.ui import create_ui
from app.web import WebMiddleware

DOCS_PAGE = """<!doctype html>
<html>
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>API · Plataforma MPC + LQR</title>
<link rel="icon" href="/static/favicon.svg" type="image/svg+xml">
<link rel="stylesheet" href="/static/swagger/swagger-ui.css">
<link rel="stylesheet" href="/static/swagger/fixes.css">
</head>
<body>
<main>
<h1 class="visually-hidden">Documentación de la API · API documentation</h1>
<div id="swagger-ui"></div>
</main>
<script src="/static/swagger/swagger-ui-bundle.js"></script>
<script src="/static/swagger/init.js"></script>
</body>
</html>"""


def create_app(jobs=None):
    jobs = jobs or JobManager()

    @asynccontextmanager
    async def lifespan(_):
        yield
        jobs.shutdown()

    api = FastAPI(
        title="Plataforma de experimentación MPC + LQR",
        version=settings.VERSION,
        description=("Simulación en MuJoCo de los controladores LQR, MPC y en cascada MPC + LQR. "
                     "Un experimento se lanza con `POST /api/experiments`, se consulta con "
                     "`GET /api/experiments/{id}` y sus resultados se descargan como archivos de texto."),
        lifespan=lifespan,
        docs_url=None,                    # served below with local files (no external CDN)
        redoc_url=None,
    )

    @api.get("/docs", include_in_schema=False)
    def docs():
        return HTMLResponse(DOCS_PAGE)

    api.state.jobs = jobs
    api.include_router(router)
    api.mount("/", create_ui(jobs))       # must be last: everything that is not /api or /docs
    return WebMiddleware(api)


app = create_app()

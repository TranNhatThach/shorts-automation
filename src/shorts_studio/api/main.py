r"""FastAPI v2 application entrypoint serving REST API v2, media streams, and React SPA.

Run:
    $env:PYTHONPATH = "src;."
    .\.venv\Scripts\python.exe -m shorts_studio.api.main
"""

from __future__ import annotations

import os
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles

from shorts_studio.api.routes import episodes, jobs, storage
from shorts_studio.core.config import FRONTEND_DIST_DIR, OUTPUT_DIR, SAFE_MEDIA_RE
from shorts_studio.core.database import init_db, session_scope
from shorts_studio.services.job_worker import worker
from shorts_studio.services.seed_data import seed_database


def create_app(db_url: Optional[str] = None, auto_seed: bool = True) -> FastAPI:
    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        init_db(db_url)
        worker.recover_orphaned_jobs()
        if auto_seed:
            with session_scope() as db:
                seed_database(db)
        yield

    app = FastAPI(
        title="Shorts Automation Studio v2",
        version="2.0.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=[
            "http://127.0.0.1:5173",
            "http://localhost:5173",
            "http://127.0.0.1:8080",
            "http://localhost:8080",
        ],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(storage.router)
    app.include_router(episodes.router)
    app.include_router(jobs.router)

    @app.get("/media/{filename}")
    def serve_media(filename: str) -> FileResponse:
        if not SAFE_MEDIA_RE.match(filename):
            raise HTTPException(status_code=400, detail="Invalid media filename.")
        target = (OUTPUT_DIR / filename).resolve()
        if target.parent != OUTPUT_DIR.resolve():
            raise HTTPException(status_code=400, detail="Path traversal blocked.")
        if not target.exists():
            raise HTTPException(status_code=404, detail="Media file not found.")
        return FileResponse(path=str(target))

    assets_dir = FRONTEND_DIST_DIR / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="frontend-assets")

    @app.get("/", response_class=HTMLResponse)
    def serve_spa() -> HTMLResponse:
        index_html = FRONTEND_DIST_DIR / "index.html"
        if index_html.exists():
            return HTMLResponse(index_html.read_text(encoding="utf-8"))
        return HTMLResponse(
            "<h1>Shorts Automation Studio v2 API</h1><p>Frontend not built yet. Run <code>npm run build</code> in <code>frontend/</code> or open <a href='/docs'>/docs</a>.</p>"
        )

    return app


app = create_app()


if __name__ == "__main__":
    import uvicorn

    port = int(os.environ.get("STUDIO_PORT", "8080"))
    print(f"Starting Shorts Automation Studio v2 at http://127.0.0.1:{port}")
    uvicorn.run(app, host="127.0.0.1", port=port)

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from .config import ConfigStore
from .downloader import DownloadError, DownloadManager
from .models import DownloadRequest, ProbeRequest, SettingsUpdate
from .security import UrlValidationError


BASE_DIR = Path(__file__).resolve().parent.parent
STATIC_DIR = BASE_DIR / "static"
config = ConfigStore()
manager = DownloadManager(config)

app = FastAPI(title="Video Downloader", version="0.1.0")
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/settings")
def get_settings():
    return config.load_settings()


@app.patch("/api/settings")
def patch_settings(update: SettingsUpdate):
    try:
        return config.update_settings(update.model_dump(exclude_none=True))
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/probe")
def probe(request: ProbeRequest):
    try:
        return manager.probe(request.url)
    except UrlValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except DownloadError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@app.post("/api/tasks")
def create_task(request: DownloadRequest):
    try:
        task = manager.enqueue(request.model_dump())
        manager.start(task.id)
        return task
    except UrlValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/api/tasks")
def list_tasks():
    return manager.list_tasks()


@app.get("/api/tasks/{task_id}")
def get_task(task_id: str):
    try:
        return manager.get_task(task_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Task not found") from exc


@app.post("/api/tasks/{task_id}/pause")
def pause_task(task_id: str):
    try:
        return manager.pause(task_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Task not found") from exc


@app.post("/api/tasks/{task_id}/cancel")
def cancel_task(task_id: str):
    try:
        return manager.cancel(task_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Task not found") from exc


@app.post("/api/tasks/{task_id}/retry")
def retry_task(task_id: str):
    try:
        return manager.retry(task_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Task not found") from exc


@app.get("/api/adapters")
def adapters():
    return manager.registry.list()


@app.exception_handler(ValueError)
def value_error_handler(_, exc: ValueError):
    return JSONResponse(status_code=400, content={"detail": str(exc)})

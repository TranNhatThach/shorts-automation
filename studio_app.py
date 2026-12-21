r"""Interactive Web Studio for Shorts Automation (FastAPI + Vanilla SPA).

Run:
    .\.venv\Scripts\python.exe studio_app.py
    # or double-click start_studio.bat -> http://127.0.0.1:8080
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Literal, Optional

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from config import BASE_DIR, EPISODES_DIR, OUTPUT_DIR
from tiktok_uploader import ENV_PATH, TOKEN_PATH as TIKTOK_TOKEN_PATH, get_config
from youtube_uploader import TOKEN_PATH as YT_TOKEN_PATH, _find_client_secret

KIDS_EPISODES_DIR = BASE_DIR / "episodes_kids"
WEB_DIR = BASE_DIR / "web"
WEEK1_QUEUE_PATH = BASE_DIR / "week1_queue.json"
KIDS_QUEUE_PATH = BASE_DIR / "youtube_kids_queue.json"

SAFE_NAME_RE = re.compile(r"^[A-Za-z0-9_\-]+\.(json|mp4|png|srt)$")
SAFE_ID_RE = re.compile(r"^[A-Za-z0-9_\-]+$")
MAX_STORED_JOBS = 50
MAX_LOG_LINES = 500
VOICES_PRESET = [
    "Hải Đăng",
    "Trúc Ly",
    "Adam bựa",
    "Thiện Minh",
    "Mai Anh",
    "Ngọc Huyền",
    "Thùy Dung",
    "Minh Đức",
    "Quang Sơn",
    "Ngọc Trân",
]


@dataclass
class JobRecord:
    id: str
    kind: str
    label: str
    command: List[str]
    status: str = "running"  # running | done | failed
    created_at: float = field(default_factory=time.time)
    finished_at: Optional[float] = None
    exit_code: Optional[int] = None
    logs: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "kind": self.kind,
            "label": self.label,
            "status": self.status,
            "created_at": self.created_at,
            "finished_at": self.finished_at,
            "exit_code": self.exit_code,
            "logs": self.logs[-200:],
        }


class JobManager:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._exec_sem = threading.Semaphore(1)
        self._jobs: Dict[str, JobRecord] = {}

    def start(self, kind: str, label: str, command: List[str]) -> JobRecord:
        job_id = uuid.uuid4().hex[:10]
        rec = JobRecord(id=job_id, kind=kind, label=label, command=command)
        with self._lock:
            self._jobs[job_id] = rec
            if len(self._jobs) > MAX_STORED_JOBS:
                oldest = sorted(self._jobs.values(), key=lambda j: j.created_at)[:-MAX_STORED_JOBS]
                for old in oldest:
                    if old.status != "running":
                        self._jobs.pop(old.id, None)
        t = threading.Thread(target=self._run, args=(rec,), daemon=True)
        t.start()
        return rec

    def _run(self, rec: JobRecord) -> None:
        env = os.environ.copy()
        env["PYTHONUNBUFFERED"] = "1"
        with self._exec_sem:
            try:
                proc = subprocess.Popen(
                    rec.command,
                    cwd=str(BASE_DIR),
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    env=env,
                )
                assert proc.stdout is not None
                for line in proc.stdout:
                    with self._lock:
                        rec.logs.append(line.rstrip("\r\n"))
                        if len(rec.logs) > MAX_LOG_LINES:
                            rec.logs = rec.logs[-MAX_LOG_LINES:]
                rc = proc.wait()
                with self._lock:
                    rec.exit_code = rc
                    rec.status = "done" if rc == 0 else "failed"
                    rec.finished_at = time.time()
            except Exception as exc:
                with self._lock:
                    rec.logs.append(f"[ERROR] {exc}")
                    rec.exit_code = -1
                    rec.status = "failed"
                    rec.finished_at = time.time()

    def list_jobs(self) -> List[Dict[str, Any]]:
        with self._lock:
            ordered = sorted(self._jobs.values(), key=lambda j: j.created_at, reverse=True)
            return [j.to_dict() for j in ordered[:30]]

    def get(self, job_id: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            rec = self._jobs.get(job_id)
            return rec.to_dict() if rec else None


jobs = JobManager()


def _episode_dir(kind: str) -> Path:
    if kind == "tech":
        return EPISODES_DIR
    if kind == "kids":
        return KIDS_EPISODES_DIR
    raise HTTPException(status_code=400, detail="Invalid episode kind; expected 'tech' or 'kids'.")


def _safe_file(directory: Path, filename: str) -> Path:
    if not SAFE_NAME_RE.match(filename):
        raise HTTPException(status_code=400, detail="Invalid filename.")
    resolved = (directory / filename).resolve()
    if resolved.parent != directory.resolve():
        raise HTTPException(status_code=400, detail="Path traversal blocked.")
    return resolved


def _validate_episode_payload(payload: Dict[str, Any], kind: str) -> None:
    ep_id = payload.get("id")
    if not isinstance(ep_id, str) or not SAFE_ID_RE.match(ep_id.strip()):
        raise HTTPException(status_code=422, detail="Episode 'id' must match ^[A-Za-z0-9_-]+$.")
    if not isinstance(payload.get("title"), str) or not payload["title"].strip():
        raise HTTPException(status_code=422, detail="Episode JSON must include non-empty string 'title'.")
    scenes = payload.get("scenes")
    if not isinstance(scenes, list) or not scenes:
        raise HTTPException(status_code=422, detail="Episode JSON must include non-empty list 'scenes'.")
    assets_root = (BASE_DIR / "assets").resolve()
    for idx, sc in enumerate(scenes, start=1):
        if not isinstance(sc, dict) or not str(sc.get("narration", "")).strip():
            raise HTTPException(status_code=422, detail=f"Scene {idx} is missing non-empty 'narration'.")
        if kind == "kids":
            raw_img = str(sc.get("image", "")).strip()
            if not raw_img or Path(raw_img).is_absolute():
                raise HTTPException(status_code=422, detail=f"Cartoon scene {idx} must use a relative 'image' path under assets/.")
            resolved_img = (BASE_DIR / raw_img).resolve()
            if assets_root not in resolved_img.parents:
                raise HTTPException(status_code=422, detail=f"Cartoon scene {idx} 'image' path escapes assets/ directory.")


def _read_json_list(path: Path) -> List[Dict[str, Any]]:
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except Exception:
        return []


def _disk_free_gb(drive: str) -> Optional[float]:
    try:
        usage = shutil.disk_usage(drive)
        return round(usage.free / (1024 ** 3), 2)
    except Exception:
        return None


def _python_exe() -> str:
    venv_py = BASE_DIR / ".venv" / "Scripts" / "python.exe"
    return str(venv_py) if venv_py.exists() else sys.executable


class EpisodeSaveRequest(BaseModel):
    content: Dict[str, Any]


class EpisodeCreateRequest(BaseModel):
    filename: str = Field(..., description="File name ending with .json")
    content: Dict[str, Any]


class RenderRequest(BaseModel):
    kind: Literal["tech", "kids"]
    filename: str
    voice: str = "Hải Đăng"
    tempo: float = Field(default=1.05, ge=0.7, le=1.5)
    engine: Literal["vieneu", "auto", "gtts", "edge"] = "vieneu"


class PublishRequest(BaseModel):
    filename: str
    platform: Literal["youtube", "tiktok"]
    title: str = ""
    privacy: Literal["public", "unlisted", "private"] = "public"
    tiktok_mode: Literal["inbox", "direct"] = "inbox"
    dry_run: bool = False


class QueueNextRequest(BaseModel):
    target: Literal["tiktok", "youtube", "both"] = "tiktok"
    privacy: Literal["public", "unlisted", "private"] = "public"
    tiktok_mode: Literal["inbox", "direct"] = "inbox"
    dry_run: bool = False


class CleanupRequest(BaseModel):
    delete_build_dirs: bool = True
    delete_uploaded_mp4s: bool = False


def create_app() -> FastAPI:
    app = FastAPI(title="Shorts Automation Studio", version="1.0.0")

    if WEB_DIR.exists():
        app.mount("/static", StaticFiles(directory=str(WEB_DIR)), name="static")

    @app.get("/", response_class=HTMLResponse)
    def serve_index() -> HTMLResponse:
        index_file = WEB_DIR / "index.html"
        if not index_file.exists():
            return HTMLResponse("<h1>Shorts Automation Studio</h1><p>Missing web/index.html</p>", status_code=500)
        return HTMLResponse(index_file.read_text(encoding="utf-8"))

    @app.get("/api/status")
    def api_status() -> Dict[str, Any]:
        cfg = get_config()
        tiktok_env_ok = bool(
            ENV_PATH.exists()
            and cfg.client_key
            and "your_client_key" not in cfg.client_key
            and cfg.client_secret
            and "your_client_secret" not in cfg.client_secret
        )
        tiktok_token_ok = TIKTOK_TOKEN_PATH.exists()
        yt_secret = _find_client_secret()
        yt_token_ok = YT_TOKEN_PATH.exists()

        OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        mp4s = list(OUTPUT_DIR.glob("*.mp4"))
        output_bytes = sum(f.stat().st_size for f in OUTPUT_DIR.rglob("*") if f.is_file())

        wk_q = _read_json_list(WEEK1_QUEUE_PATH)
        kids_q = _read_json_list(KIDS_QUEUE_PATH)

        return {
            "app": "Shorts Automation Studio",
            "voices": VOICES_PRESET,
            "tiktok": {
                "env_configured": tiktok_env_ok,
                "token_ready": tiktok_token_ok,
                "default_mode": cfg.default_mode,
            },
            "youtube": {
                "client_secret_ready": yt_secret is not None,
                "token_ready": yt_token_ok,
            },
            "storage": {
                "c_free_gb": _disk_free_gb("C:\\"),
                "d_free_gb": _disk_free_gb("D:\\"),
                "output_mb": round(output_bytes / (1024 * 1024), 2),
                "rendered_mp4_count": len(mp4s),
            },
            "queues": {
                "tiktok_total": len(wk_q),
                "tiktok_uploaded": sum(1 for x in wk_q if x.get("tiktok_publish_id")),
                "kids_total": len(kids_q),
                "kids_uploaded": sum(1 for x in kids_q if x.get("youtube_url")),
            },
        }

    @app.get("/api/episodes")
    def api_list_episodes() -> Dict[str, List[Dict[str, Any]]]:
        result: Dict[str, List[Dict[str, Any]]] = {"tech": [], "kids": []}
        for kind, folder in (("tech", EPISODES_DIR), ("kids", KIDS_EPISODES_DIR)):
            if not folder.exists():
                continue
            for p in sorted(folder.glob("*.json")):
                try:
                    data = json.loads(p.read_text(encoding="utf-8"))
                except Exception:
                    continue
                scenes = data.get("scenes", [])
                words = sum(len(str(s.get("narration", "")).split()) for s in scenes if isinstance(s, dict))
                ep_id = str(data.get("id", p.stem))
                mp4_exists = (OUTPUT_DIR / f"{ep_id}.mp4").exists()
                missing_art = 0
                if kind == "kids":
                    for s in scenes:
                        img = str(s.get("image", ""))
                        if not img or not (BASE_DIR / img).exists():
                            missing_art += 1
                result[kind].append(
                    {
                        "kind": kind,
                        "filename": p.name,
                        "id": ep_id,
                        "title": data.get("title", p.stem),
                        "channel_tag": data.get("channel_tag", ""),
                        "scene_count": len(scenes),
                        "word_count": words,
                        "mp4_exists": mp4_exists,
                        "missing_art": missing_art,
                    }
                )
        return result

    @app.get("/api/episodes/{kind}/{filename}")
    def api_get_episode(kind: str, filename: str) -> Dict[str, Any]:
        target = _safe_file(_episode_dir(kind), filename)
        if not target.exists():
            raise HTTPException(status_code=404, detail="Episode not found.")
        return {"kind": kind, "filename": filename, "content": json.loads(target.read_text(encoding="utf-8"))}

    @app.put("/api/episodes/{kind}/{filename}")
    def api_save_episode(kind: str, filename: str, req: EpisodeSaveRequest) -> Dict[str, Any]:
        target = _safe_file(_episode_dir(kind), filename)
        _validate_episode_payload(req.content, kind)
        target.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=str(target.parent), suffix=".tmp", delete=False) as tf:
            tf.write(json.dumps(req.content, indent=2, ensure_ascii=False) + "\n")
            tmp_path = Path(tf.name)
        tmp_path.replace(target)
        return {"saved": True, "filename": filename}

    @app.post("/api/episodes/{kind}")
    def api_create_episode(kind: str, req: EpisodeCreateRequest) -> Dict[str, Any]:
        target = _safe_file(_episode_dir(kind), req.filename)
        if target.exists():
            raise HTTPException(status_code=409, detail="Episode file already exists.")
        _validate_episode_payload(req.content, kind)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(req.content, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        return {"created": True, "filename": req.filename}

    @app.get("/api/queues")
    def api_queues() -> Dict[str, Any]:
        return {
            "tiktok_queue": _read_json_list(WEEK1_QUEUE_PATH),
            "kids_queue": _read_json_list(KIDS_QUEUE_PATH),
        }

    @app.get("/api/outputs")
    def api_outputs() -> Dict[str, List[Dict[str, Any]]]:
        OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        items = []
        for p in sorted(OUTPUT_DIR.glob("*.mp4"), key=lambda x: x.stat().st_mtime, reverse=True):
            st = p.stat()
            preview = OUTPUT_DIR / f"{p.stem}_preview.png"
            items.append(
                {
                    "filename": p.name,
                    "stem": p.stem,
                    "size_mb": round(st.st_size / (1024 * 1024), 2),
                    "modified_ts": st.st_mtime,
                    "video_url": f"/media/{p.name}",
                    "preview_url": f"/media/{preview.name}" if preview.exists() else None,
                }
            )
        return {"outputs": items}

    @app.get("/media/{filename}")
    def api_media(filename: str) -> FileResponse:
        target = _safe_file(OUTPUT_DIR, filename)
        if not target.exists():
            raise HTTPException(status_code=404, detail="Media file not found.")
        return FileResponse(path=str(target))

    @app.delete("/api/outputs/{filename}")
    def api_delete_output(filename: str) -> Dict[str, Any]:
        target = _safe_file(OUTPUT_DIR, filename)
        if not target.exists():
            raise HTTPException(status_code=404, detail="Output file not found.")
        removed = [target.name]
        target.unlink()
        for sibling in (OUTPUT_DIR / f"{target.stem}.srt", OUTPUT_DIR / f"{target.stem}_preview.png"):
            if sibling.exists():
                sibling.unlink()
                removed.append(sibling.name)
        build_dir = OUTPUT_DIR / f"_build_{target.stem}"
        if build_dir.exists() and build_dir.is_dir():
            shutil.rmtree(build_dir, ignore_errors=True)
            removed.append(build_dir.name)
        return {"deleted": removed}

    @app.post("/api/outputs/cleanup")
    def api_cleanup(req: CleanupRequest) -> Dict[str, Any]:
        removed: List[str] = []
        if req.delete_build_dirs and OUTPUT_DIR.exists():
            for d in OUTPUT_DIR.glob("_build_*"):
                if d.is_dir():
                    shutil.rmtree(d, ignore_errors=True)
                    removed.append(d.name)
        if req.delete_uploaded_mp4s:
            uploaded_stems = set()
            for q in (_read_json_list(WEEK1_QUEUE_PATH), _read_json_list(KIDS_QUEUE_PATH)):
                for item in q:
                    if item.get("status") == "uploaded" and item.get("output_mp4"):
                        uploaded_stems.add(Path(str(item["output_mp4"])).stem)
            for stem in uploaded_stems:
                for ext in (".mp4", ".srt", "_preview.png"):
                    p = OUTPUT_DIR / f"{stem}{ext}"
                    if p.exists():
                        p.unlink()
                        removed.append(p.name)
        return {"removed": removed, "count": len(removed)}

    @app.post("/api/jobs/render")
    def api_job_render(req: RenderRequest) -> Dict[str, Any]:
        voice = req.voice.strip()
        if not voice or voice.startswith("-") or len(voice) > 40:
            raise HTTPException(status_code=422, detail="Invalid voice name.")
        ep_path = _safe_file(_episode_dir(req.kind), req.filename)
        if not ep_path.exists():
            raise HTTPException(status_code=404, detail="Episode not found.")
        script = "build_video.py" if req.kind == "tech" else "build_cartoon_video.py"
        cmd = [
            _python_exe(),
            str(BASE_DIR / script),
            str(ep_path),
            "--voice", voice,
            "--tempo", str(req.tempo),
            "--engine", req.engine,
        ]
        rec = jobs.start("render", f"Render {req.filename} ({voice})", cmd)
        return rec.to_dict()

    @app.post("/api/jobs/publish")
    def api_job_publish(req: PublishRequest) -> Dict[str, Any]:
        video_path = _safe_file(OUTPUT_DIR, req.filename)
        if not video_path.exists():
            raise HTTPException(status_code=404, detail="MP4 file not found in output/.")
        if req.platform == "youtube":
            cmd = [
                _python_exe(),
                str(BASE_DIR / "youtube_uploader.py"),
                "upload",
                str(video_path),
                "--title", req.title.strip() or video_path.stem,
                "--privacy", req.privacy,
            ]
            if req.dry_run:
                cmd.append("--dry-run")
        else:
            cmd = [
                _python_exe(),
                str(BASE_DIR / "tiktok_uploader.py"),
                "upload",
                str(video_path),
                "--mode", req.tiktok_mode,
            ]
            if req.title.strip():
                cmd.extend(["--title", req.title.strip()])
            if req.dry_run:
                cmd.append("--dry-run")
        rec = jobs.start("publish", f"Upload {req.filename} -> {req.platform}", cmd)
        return rec.to_dict()

    @app.post("/api/jobs/queue-next")
    def api_job_queue_next(req: QueueNextRequest) -> Dict[str, Any]:
        cmd = [
            _python_exe(),
            str(BASE_DIR / "run_week_schedule.py"),
            "--next",
            "--target", req.target,
            "--privacy", req.privacy,
            "--mode", req.tiktok_mode,
        ]
        if req.dry_run:
            cmd.append("--dry-run")
        rec = jobs.start("queue", f"Queue next ({req.target})", cmd)
        return rec.to_dict()

    @app.get("/api/jobs")
    def api_list_jobs() -> Dict[str, Any]:
        return {"jobs": jobs.list_jobs()}

    @app.get("/api/jobs/{job_id}")
    def api_get_job(job_id: str) -> Dict[str, Any]:
        rec = jobs.get(job_id)
        if rec is None:
            raise HTTPException(status_code=404, detail="Job not found.")
        return rec

    return app


app = create_app()


if __name__ == "__main__":
    import uvicorn

    port = int(os.environ.get("STUDIO_PORT", "8080"))
    print(f"Starting Shorts Automation Studio at http://127.0.0.1:{port}")
    uvicorn.run(app, host="127.0.0.1", port=port)

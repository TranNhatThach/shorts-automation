"""System status, rendered outputs gallery, and safe storage cleanup endpoints."""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from shorts_studio.api.schemas import CleanupRequest
from shorts_studio.core.config import BASE_DIR, OUTPUT_DIR, SAFE_MEDIA_RE, VOICES_PRESET
from shorts_studio.core.database import get_db
from shorts_studio.core.models import Episode
from shorts_studio.publishers.tiktok import tiktok_auth_status
from shorts_studio.publishers.youtube import youtube_auth_status
from shorts_studio.services.episode_service import get_grouped_counts

router = APIRouter(prefix="/api/v2", tags=["system"])


def _disk_free_gb(path: Path) -> Optional[float]:
    try:
        return round(shutil.disk_usage(str(path)).free / (1024 ** 3), 2)
    except Exception:
        return None


def _safe_output_path(filename: str) -> Path:
    if not SAFE_MEDIA_RE.match(filename):
        raise HTTPException(status_code=400, detail="Invalid media filename.")
    resolved = (OUTPUT_DIR / filename).resolve()
    if resolved.parent != OUTPUT_DIR.resolve():
        raise HTTPException(status_code=400, detail="Path traversal blocked.")
    return resolved


@router.get("/status")
def system_status(db: Session = Depends(get_db)) -> Dict[str, Any]:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    mp4s = list(OUTPUT_DIR.glob("*.mp4"))
    out_bytes = sum(f.stat().st_size for f in OUTPUT_DIR.rglob("*") if f.is_file())
    counts = get_grouped_counts(db)

    return {
        "app": "Shorts Automation Studio v2",
        "voices": VOICES_PRESET,
        "youtube": youtube_auth_status(),
        "tiktok": tiktok_auth_status(),
        "storage": {
            "workspace_free_gb": _disk_free_gb(BASE_DIR),
            "system_free_gb": _disk_free_gb(Path("C:\\")) if Path("C:\\").exists() else _disk_free_gb(Path("/")),
            "output_mb": round(out_bytes / (1024 * 1024), 2),
            "rendered_mp4_count": len(mp4s),
        },
        "counts": counts,
    }


@router.get("/outputs")
def list_outputs() -> Dict[str, List[Dict[str, Any]]]:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    items = []
    for p in sorted(OUTPUT_DIR.glob("*.mp4"), key=lambda x: x.stat().st_mtime, reverse=True):
        st = p.stat()
        prev = OUTPUT_DIR / f"{p.stem}_preview.png"
        items.append({
            "filename": p.name,
            "slug": p.stem,
            "size_mb": round(st.st_size / (1024 * 1024), 2),
            "modified_ts": st.st_mtime,
            "video_url": f"/media/{p.name}",
            "preview_url": f"/media/{prev.name}" if prev.exists() else None,
        })
    return {"outputs": items}


@router.delete("/outputs/{filename}")
def delete_output(filename: str, db: Session = Depends(get_db)) -> Dict[str, Any]:
    target = _safe_output_path(filename)
    if not target.exists():
        raise HTTPException(status_code=404, detail="Output file not found.")
    removed = [target.name]
    target.unlink()
    for sib in (OUTPUT_DIR / f"{target.stem}.srt", OUTPUT_DIR / f"{target.stem}_preview.png"):
        if sib.exists():
            sib.unlink()
            removed.append(sib.name)
    bdir = OUTPUT_DIR / f"_build_{target.stem}"
    if bdir.exists() and bdir.is_dir():
        shutil.rmtree(bdir, ignore_errors=True)
        removed.append(bdir.name)
    ep = db.scalar(select(Episode).where(Episode.slug == target.stem))
    if ep is not None:
        ep.output_mp4 = None
        if ep.status == "rendered":
            ep.status = "ready"
        db.commit()
    return {"deleted": removed}


@router.post("/storage/cleanup")
def cleanup_storage(req: CleanupRequest, db: Session = Depends(get_db)) -> Dict[str, Any]:
    removed: List[str] = []
    if req.delete_build_dirs and OUTPUT_DIR.exists():
        for d in OUTPUT_DIR.glob("_build_*"):
            if d.is_dir():
                shutil.rmtree(d, ignore_errors=True)
                removed.append(d.name)
    if req.delete_published_mp4s:
        pub_eps = db.scalars(select(Episode).where(Episode.status == "published")).all()
        for ep in pub_eps:
            for ext in (".mp4", ".srt", "_preview.png"):
                p = OUTPUT_DIR / f"{ep.slug}{ext}"
                if p.exists():
                    p.unlink()
                    removed.append(p.name)
            ep.output_mp4 = None
        db.commit()
    return {"removed": removed, "count": len(removed)}

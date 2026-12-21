"""Tier 3, 4 & 5 Cold Tests: FastAPI v2 API (1 Happy : >=3 Negative), Fault Injection & Concurrency."""

from __future__ import annotations

import concurrent.futures
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from shorts_studio.api.main import create_app
from shorts_studio.core.database import session_scope
from shorts_studio.core.models import Job
from shorts_studio.services import job_worker as job_worker_mod


@pytest.fixture()
def client(tmp_path: Path):
    db_file = tmp_path / "api_cold.db"
    app = create_app(db_url=f"sqlite:///{db_file.as_posix()}", auto_seed=False)
    with TestClient(app) as c:
        yield c


def _sample_episode(slug: str = "cold_ep_01", channel_type: str = "tech") -> dict:
    return {
        "slug": slug,
        "channel_type": channel_type,
        "title": "Cold Test Video",
        "channel_tag": "AI & GAME",
        "voice": "Hải Đăng",
        "tempo": 1.05,
        "description": "Mô tả test",
        "tags_json": ["AI", "Shorts"],
        "scenes": [
            {"scene_type": "intro", "headline": "Hook", "narration": "Bạn có biết điều này không?"},
            {"scene_type": "item", "headline": "Fact 1", "narration": "Đây là nội dung chính."},
            {"scene_type": "outro", "headline": "CTA", "narration": "Follow ngay nhé!"},
        ],
    }


def test_episode_crud_happy_path_and_negative_cases(client: TestClient):
    # Happy path: Create
    r = client.post("/api/v2/episodes", json=_sample_episode("cold_ep_01"))
    assert r.status_code == 201, r.text
    created = r.json()
    assert created["slug"] == "cold_ep_01"
    assert len(created["scenes"]) == 3

    # Negative 1: Duplicate slug -> 409 Conflict
    r_dup = client.post("/api/v2/episodes", json=_sample_episode("cold_ep_01"))
    assert r_dup.status_code == 409

    # Negative 2: Path traversal slug -> 422
    r_trav = client.post("/api/v2/episodes", json=_sample_episode("../evil_slug"))
    assert r_trav.status_code == 422

    # Negative 3: Empty scenes -> 422
    bad_empty = _sample_episode("cold_empty_scenes")
    bad_empty["scenes"] = []
    assert client.post("/api/v2/episodes", json=bad_empty).status_code == 422

    # Negative 4: Out-of-bounds tempo -> 422
    bad_tempo = _sample_episode("cold_bad_tempo")
    bad_tempo["tempo"] = 4.5
    assert client.post("/api/v2/episodes", json=bad_tempo).status_code == 422

    # Negative 5: Path traversal in scene.image_path -> 422
    bad_img = _sample_episode("cold_bad_img", channel_type="kids")
    bad_img["scenes"][0]["image_path"] = "../../.env"
    assert client.post("/api/v2/episodes", json=bad_img).status_code == 422

    # Happy path: Read & List
    assert client.get("/api/v2/episodes/cold_ep_01").status_code == 200
    assert len(client.get("/api/v2/episodes").json()) == 1
    assert client.get("/api/v2/episodes/does_not_exist").status_code == 404

    # Happy path: Update + Negative update cases
    r_upd = client.put(
        "/api/v2/episodes/cold_ep_01",
        json={"title": "Updated Title", "tempo": 1.15},
    )
    assert r_upd.status_code == 200
    assert r_upd.json()["title"] == "Updated Title"
    assert client.put("/api/v2/episodes/missing_ep", json={"title": "X"}).status_code == 404
    assert client.put("/api/v2/episodes/cold_ep_01", json={"tempo": 0.1}).status_code == 422

    # Happy path: Delete + verify 404 on second delete
    assert client.delete("/api/v2/episodes/cold_ep_01").status_code == 200
    assert client.get("/api/v2/episodes/cold_ep_01").status_code == 404
    assert client.delete("/api/v2/episodes/cold_ep_01").status_code == 404


def test_delete_blocked_when_active_job_running(client: TestClient):
    r = client.post("/api/v2/episodes", json=_sample_episode("busy_ep"))
    assert r.status_code == 201
    ep_id = r.json()["id"]

    with session_scope() as db:
        db.add(Job(id="active_job_1", episode_id=ep_id, job_type="render", label="Active render", status="running"))
        db.commit()

    r_del = client.delete("/api/v2/episodes/busy_ep")
    assert r_del.status_code == 409


def test_status_and_media_security_boundaries(client: TestClient):
    r = client.get("/api/v2/status")
    assert r.status_code == 200
    raw = r.text.lower()
    for forbidden in ("access_token", "refresh_token", '"client_secret"', "tiktok_client_secret", "ya29.", "act."):
        assert forbidden not in raw

    # Media endpoint negative cases
    assert client.get("/media/secret.env").status_code == 400
    assert client.get("/media/..%2F.env").status_code in (400, 404)
    assert client.get("/media/nonexistent_video_999.mp4").status_code == 404

    # Delete output negative cases
    assert client.delete("/api/v2/outputs/secret.env").status_code == 400
    assert client.delete("/api/v2/outputs/nonexistent_video_999.mp4").status_code == 404


def test_job_endpoints_negative_and_fault_injection(client: TestClient, monkeypatch: pytest.MonkeyPatch):
    client.post("/api/v2/episodes", json=_sample_episode("unrendered_ep"))

    # Negative 1: Render missing episode -> 404
    assert client.post("/api/v2/episodes/no_such_ep/render", json={"engine": "vieneu"}).status_code == 404
    # Negative 2: Publish missing episode -> 404
    assert (
        client.post(
            "/api/v2/episodes/no_such_ep/publish",
            json={"platform": "youtube", "dry_run": True},
        ).status_code
        == 404
    )
    # Negative 3: Publish unrendered episode -> 422
    assert (
        client.post(
            "/api/v2/episodes/unrendered_ep/publish",
            json={"platform": "youtube", "dry_run": True},
        ).status_code
        == 422
    )
    # Negative 4: Unknown job ID -> 404
    assert client.get("/api/v2/jobs/missing_job_id").status_code == 404

    # Tier 4 Fault Injection: worker refuses duplicate active job -> 409 Conflict
    def _raise_conflict(**_kwargs):
        raise RuntimeError("Episode already has an active render job.")

    monkeypatch.setattr(job_worker_mod.worker, "enqueue_render", _raise_conflict)
    r_fault = client.post("/api/v2/episodes/unrendered_ep/render", json={"engine": "vieneu"})
    assert r_fault.status_code == 409


def test_concurrency_duplicate_create_returns_single_201_and_rest_409(client: TestClient):
    payload = _sample_episode("race_condition_ep")

    def _post():
        return client.post("/api/v2/episodes", json=payload).status_code

    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
        codes = list(pool.map(lambda _: _post(), range(5)))

    assert codes.count(201) == 1, f"Expected exactly one 201, got {codes}"
    assert all(c in (201, 409) for c in codes), f"Unexpected 5xx/error in concurrency test: {codes}"

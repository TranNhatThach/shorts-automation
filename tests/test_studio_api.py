"""Integration & security tests for the Shorts Automation Studio FastAPI backend."""

from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient

from studio_app import create_app

client = TestClient(create_app())


def test_index_and_status_no_secret_leak():
    r_home = client.get("/")
    assert r_home.status_code == 200
    assert "Shorts Automation Studio" in r_home.text

    r_status = client.get("/api/status")
    assert r_status.status_code == 200
    body = r_status.json()
    assert "tiktok" in body and "youtube" in body and "storage" in body and "queues" in body
    raw = json.dumps(body)
    assert "client_secret" not in raw.lower() or "client_secret_ready" in raw
    assert "refresh_token" not in raw
    assert "access_token" not in raw


def test_episodes_list_and_path_traversal_blocked():
    r_list = client.get("/api/episodes")
    assert r_list.status_code == 200
    data = r_list.json()
    assert len(data["tech"]) >= 1
    assert len(data["kids"]) >= 1

    # Path traversal must be rejected cleanly with 400 or 404 (never 200)
    r_bad = client.get("/api/episodes/tech/..%2F.env")
    assert r_bad.status_code in (400, 404)

    r_bad_media = client.get("/media/..%2F.env")
    assert r_bad_media.status_code in (400, 404)


def test_episode_validation_and_roundtrip(tmp_path: Path, monkeypatch):
    import studio_app

    monkeypatch.setattr(studio_app, "EPISODES_DIR", tmp_path)
    test_client = TestClient(create_app())

    # Reject invalid payload missing scenes
    r_inv = test_client.post(
        "/api/episodes/tech",
        json={"filename": "bad.json", "content": {"id": "bad", "title": "Bad", "scenes": []}},
    )
    assert r_inv.status_code == 422

    # Reject path traversal in episode id and kids image path
    r_bad_id = test_client.post(
        "/api/episodes/tech",
        json={"filename": "bad_id.json", "content": {"id": "../evil", "title": "Evil", "scenes": [{"narration": "hi"}]}},
    )
    assert r_bad_id.status_code == 422

    r_bad_img = test_client.post(
        "/api/episodes/kids",
        json={"filename": "bad_img.json", "content": {"id": "ok_id", "title": "Kids", "scenes": [{"image": "../../.env", "narration": "hi"}]}},
    )
    assert r_bad_img.status_code == 422

    # Reject argument injection in render voice
    r_bad_voice = test_client.post(
        "/api/jobs/render",
        json={"kind": "tech", "filename": "unit_ep.json", "voice": "--help"},
    )
    assert r_bad_voice.status_code == 422

    # Create valid episode, read back, and update
    valid = {
        "id": "unit_ep",
        "title": "Unit Test Episode",
        "channel_tag": "TEST",
        "scenes": [{"type": "intro", "narration": "Xin chào kiểm thử."}],
    }
    r_create = test_client.post("/api/episodes/tech", json={"filename": "unit_ep.json", "content": valid})
    assert r_create.status_code == 200
    assert (tmp_path / "unit_ep.json").exists()

    r_get = test_client.get("/api/episodes/tech/unit_ep.json")
    assert r_get.status_code == 200
    assert r_get.json()["content"]["title"] == "Unit Test Episode"


def test_queues_outputs_and_jobs_endpoints():
    assert client.get("/api/queues").status_code == 200
    assert client.get("/api/outputs").status_code == 200
    assert client.get("/api/jobs").status_code == 200
    assert client.get("/api/jobs/nonexistent").status_code == 404

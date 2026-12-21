"""Tier 1 & 2 Cold Tests: SQLite PRAGMA foreign_keys/WAL, CASCADE deletes, N+1 guard, and seed idempotency."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
from sqlalchemy import event, select, text
from sqlalchemy.exc import IntegrityError

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from shorts_studio.core.database import create_studio_engine, init_db, session_scope
from shorts_studio.core.models import Episode, Job, Publication, Scene
from shorts_studio.services import episode_service as svc
from shorts_studio.services.seed_data import seed_database


@pytest.fixture()
def isolated_db(tmp_path: Path):
    db_file = tmp_path / "cold_test.db"
    engine = init_db(f"sqlite:///{db_file.as_posix()}")
    yield engine
    engine.dispose()


def test_sqlite_pragmas_foreign_keys_and_wal(isolated_db):
    with isolated_db.connect() as conn:
        fk = conn.execute(text("PRAGMA foreign_keys")).scalar()
        jm = conn.execute(text("PRAGMA journal_mode")).scalar()
    assert fk == 1, "SQLite PRAGMA foreign_keys MUST be ON"
    assert str(jm).lower() == "wal", "SQLite WAL mode MUST be enabled"


def test_cascade_delete_removes_all_children(isolated_db):
    with session_scope() as db:
        ep = svc.create_episode(
            db,
            {
                "slug": "cascade_check_ep",
                "channel_type": "tech",
                "title": "Cascade Test Episode",
                "scenes": [
                    {"scene_type": "intro", "heading": "H1", "narration": "Intro text"},
                    {"scene_type": "outro", "heading": "H2", "narration": "Outro text"},
                ],
            },
        )
        db.add(Job(id="job_cascade_1", episode_id=ep.id, job_type="render", label="Render test", status="done"))
        db.add(Publication(episode_id=ep.id, platform="youtube", mode="public", status="published", external_id="abc"))
        db.commit()
        ep_id = ep.id

    with session_scope() as db:
        svc.delete_episode(db, "cascade_check_ep")

    with session_scope() as db:
        assert db.get(Episode, ep_id) is None
        assert db.scalars(select(Scene).where(Scene.episode_id == ep_id)).all() == []
        assert db.scalars(select(Job).where(Job.episode_id == ep_id)).all() == []
        assert db.scalars(select(Publication).where(Publication.episode_id == ep_id)).all() == []


def test_unique_slug_constraint_enforced(isolated_db):
    with session_scope() as db:
        db.add(Episode(slug="dup_slug_1", channel_type="tech", title="First"))
        db.commit()

    with pytest.raises(IntegrityError):
        with session_scope() as db:
            db.add(Episode(slug="dup_slug_1", channel_type="kids", title="Second"))
            db.commit()


def test_seed_database_is_idempotent_and_grouped_counts_match(isolated_db):
    with session_scope() as db:
        first = seed_database(db)
        second = seed_database(db)
        counts = svc.get_grouped_counts(db)

    assert first["episodes_seeded"] > 0
    assert second["episodes_seeded"] == 0
    assert counts["episodes_total"] == first["episodes_seeded"]
    assert counts["tech_total"] + counts["kids_total"] == counts["episodes_total"]


def test_list_episodes_zero_n_plus_1_queries(isolated_db):
    with session_scope() as db:
        for i in range(12):
            svc.create_episode(
                db,
                {
                    "slug": f"nplus1_ep_{i:02d}",
                    "channel_type": "tech" if i % 2 == 0 else "kids",
                    "title": f"Episode {i}",
                    "scenes": [
                        {
                            "scene_type": "intro",
                            "headline": "H",
                            "narration": f"Line {i}",
                            "image_path": "assets/demo_scene.png" if i % 2 else "",
                        },
                        {
                            "scene_type": "outro",
                            "headline": "O",
                            "narration": f"End {i}",
                            "image_path": "assets/demo_scene.png" if i % 2 else "",
                        },
                    ],
                },
            )

    query_count = 0

    def _count_queries(*_args):
        nonlocal query_count
        query_count += 1

    event.listen(isolated_db, "before_cursor_execute", _count_queries)
    try:
        with session_scope() as db:
            eps = svc.list_episodes(db)
            # Access eagerly loaded children to ensure zero lazy-load queries fire
            total_scenes = sum(len(e.scenes) for e in eps)
            total_pubs = sum(len(e.publications) for e in eps)
    finally:
        event.remove(isolated_db, "before_cursor_execute", _count_queries)

    assert len(eps) == 12
    assert total_scenes == 24
    assert total_pubs == 0
    assert query_count <= 4, f"Expected <=4 eager queries (selectinload), got {query_count} (N+1 regression!)"

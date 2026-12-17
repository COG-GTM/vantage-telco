from concurrent.futures import ThreadPoolExecutor
import pytest
from fastapi.testclient import TestClient

from tools.control_room.server import Event, GO, Store, create_app

HEADERS = {"X-Control-Room-Writer": "1"}


@pytest.fixture
def client(tmp_path):
    with TestClient(create_app(tmp_path / "events.sqlite3")) as client:
        yield client


def post(client, data, event_id="event-1", at="2026-12-17T05:13:00Z"):
    return client.post("/api/events", json={"event_id": event_id, "at": at, "data": data}, headers=HEADERS)


def test_seed_only_and_unknown_measurement(client):
    snapshot = client.get("/api/snapshot").json()
    assert snapshot["event_count"] == 9
    assert len(snapshot["stories"]) == 8
    assert all(s["state"] == "To Do" and s["spec"] is None for s in snapshot["stories"])
    assert snapshot["scoreboard"] == {"specs": 0, "prs": 0, "verified": 0, "merged": 0, "differing": None, "total": None, "at": None}
    assert snapshot["history"] == [{"at": GO, "counts": {"To Do": 6, "In Progress": 0, "In Review": 0, "Verified": 0, "Merged": 0}}]
    assert len(snapshot["activity"]) == 1
    assert snapshot["decisions"] == []


def test_full_story_update_and_verify_only_exclusion(client):
    assert post(client, {"type": "story.update", "story_id": "tax-base", "state": "Verified", "spec": "Actual spec",
                         "pr_url": "https://github.com/COG-GTM/vantage-telco/pull/1", "session_url": "https://devin.ai/sessions/real",
                         "blocked_finance": True, "auditor": {"branch": "tax-branch", "differing": 0, "total": 200, "regressions": 0}}).status_code == 200
    assert post(client, {"type": "story.update", "story_id": "multi-line-discount", "state": "Merged", "spec": "Verify only"}, "verify").status_code == 200
    snapshot = client.get("/api/snapshot").json()
    assert snapshot["scoreboard"]["verified"] == 1
    assert snapshot["scoreboard"]["merged"] == 0
    assert snapshot["scoreboard"]["specs"] == snapshot["scoreboard"]["prs"] == 1
    story = snapshot["stories"][1]
    assert story["blocked_finance"] is True and story["auditor"]["branch"] == "tax-branch"
    assert len(snapshot["history"]) == 2
    assert sum(snapshot["history"][-1]["counts"].values()) == 6


def test_out_of_order_event_replay_preserves_event_and_arrival_times(client):
    post(client, {"type": "story.update", "story_id": "proration", "state": "Merged"}, "later", "2026-12-17T05:16:00Z")
    post(client, {"type": "story.update", "story_id": "proration", "state": "In Progress"}, "earlier", "2026-12-17T05:14:00Z")
    snapshot = client.get("/api/snapshot").json()
    assert snapshot["stories"][2]["state"] == "Merged"
    assert [p["counts"]["In Progress"] for p in snapshot["history"]] == [0, 1, 0]
    events = client.get("/api/events").json()
    earlier = next(e for e in events if e["event_id"] == "earlier")
    later = next(e for e in events if e["event_id"] == "later")
    assert earlier["at"] < later["at"] and earlier["seq"] > later["seq"]


def test_idempotency_conflicts_and_no_read_side_effects(client):
    data = {"type": "activity", "message": "Real milestone"}
    first = post(client, data)
    second = post(client, data)
    assert first.status_code == second.status_code == 200
    assert second.json()["duplicate"] is True
    assert post(client, {"type": "activity", "message": "Different"}).status_code == 409
    for _ in range(3):
        assert client.get("/api/snapshot").json()["event_count"] == 10


def test_decisions_and_overall_parity(client):
    decision = {"type": "decision.upsert", "decision_id": "tax", "title": "Tax base", "status": "open", "waiting_on": "Finance"}
    post(client, decision)
    post(client, {**decision, "status": "resolved", "details": "Actual ruling"}, "resolve", "2026-12-17T05:14:00Z")
    post(client, {"type": "scoreboard.update", "differing": 152, "total": 200}, "parity")
    snapshot = client.get("/api/snapshot").json()
    assert snapshot["decisions"][0]["status"] == "resolved"
    assert snapshot["scoreboard"]["differing"] == 152
    assert len(snapshot["activity"]) == 4


@pytest.mark.parametrize("data", [
    {"type": "story.update", "story_id": "unknown", "state": "Merged"},
    {"type": "story.update", "story_id": "tax-base", "state": None},
    {"type": "story.update", "story_id": "tax-base", "state": "Done"},
    {"type": "story.update", "story_id": "tax-base", "pr_url": "javascript:alert(1)"},
    {"type": "story.update", "story_id": "tax-base"},
    {"type": "scoreboard.update", "differing": 201, "total": 200},
    {"type": "scoreboard.update", "differing": -1, "total": 200},
    {"type": "scoreboard.update", "differing": 0, "total": 200, "merged": 6},
])
def test_invalid_writes_leave_store_unchanged(client, data):
    assert post(client, data).status_code == 422
    assert client.get("/api/snapshot").json()["event_count"] == 9


@pytest.mark.parametrize("at", ["2026-12-17T05:13:00", "2025-01-01T00:00:00Z", "2099-01-01T00:00:00Z", "bad"])
def test_invalid_timestamps(client, at):
    assert post(client, {"type": "activity", "message": "No write"}, at=at).status_code == 422


def test_proxy_auth_contract_csrf_and_safe_probe(client):
    assert client.post("/api/events", json={}).status_code == 403
    assert client.post("/api/writer-check", headers={**HEADERS, "Sec-Fetch-Site": "cross-site"}).status_code == 403
    assert client.post("/api/writer-check", headers=HEADERS).json()["ok"] is True
    assert client.get("/api/snapshot").json()["event_count"] == 9
    assert "default-src 'self'" in client.get("/").headers["content-security-policy"]


def test_restart_concurrent_appends_and_external_db(tmp_path):
    path = tmp_path / "durable.sqlite3"
    store = Store(path)
    def append(i):
        store.append(Event(event_id=f"concurrent-{i}", data={"type": "activity", "message": f"activity {i}"}))
    with ThreadPoolExecutor(max_workers=5) as pool:
        list(pool.map(append, range(20)))
    assert Store(path).snapshot()["event_count"] == 29
    from pathlib import Path
    with pytest.raises(RuntimeError, match="outside"):
        Store(Path(__file__).parents[1] / "bad.sqlite3")


def test_field_clear_and_equal_time_grouping(client):
    post(client, {"type": "story.update", "story_id": "tax-base", "spec": "Old", "state": "In Progress"})
    post(client, {"type": "story.update", "story_id": "overage-rating", "state": "In Review"}, "same-time")
    post(client, {"type": "story.update", "story_id": "tax-base", "spec": None}, "clear")
    snapshot = client.get("/api/snapshot").json()
    assert snapshot["stories"][1]["spec"] is None
    assert len(snapshot["history"]) == 2
    assert snapshot["history"][-1]["counts"]["To Do"] == 4

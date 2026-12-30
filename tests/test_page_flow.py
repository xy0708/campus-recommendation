from fastapi.testclient import TestClient
from app import main
from app.service import CampusService
from ml.llm_client import LLMClient


def test_demo_flow(tmp_path, monkeypatch):
    service = CampusService(main.ROOT, tmp_path / "demo.db", llm=LLMClient(backend="mock"))
    monkeypatch.setattr(main, "service", service)
    user = {"user_id": "u0100"}
    with TestClient(main.app) as client:
        assert 'value="u0100"' in client.get("/").text
        assert client.post("/api/login", json=user).json()["user_id"] == "u0100"
        assert client.post("/api/login", json={"user_id": "u9999"}).status_code == 404
        assert client.get("/api/recommend?user_id=u0100&k=0").status_code == 422
        url = "/api/recommend?user_id=u0002&k=3"
        before = client.get("/api/recommend?user_id=u0100&k=3").json()
        # u0002 has already interacted with every catalog item.
        assert client.get(url).json() == []
        assert len(before) == 3 and all(x["reason"] and x["reason_evidence"] for x in before)
        ok = "今晚图书馆自习，有人一起吗"
        bad = "专业代写作业包过"
        ids = []
        for text, allowed in [(ok, True), (bad, False)]:
            result = client.post("/api/publish", json={**user, "text": text}).json()
            assert result["published"] is allowed
            ids.append(result["audit_id"])
            feed = client.get(url).json()
            assert feed[0]["algorithm"] == "approved_recent" and feed[0]["title"] == ok
            assert bad not in [item["title"] for item in feed]
        assert [row["id"] for row in client.get("/api/audit").json()] == ids[::-1]

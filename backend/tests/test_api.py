from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health():
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


def test_chat():
    resp = client.post("/chat", json={"message": "olá"})
    assert resp.status_code == 200
    assert resp.json() == {"reply": "Recebido: olá"}

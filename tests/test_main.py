from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health_returns_ok():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_list_quotes_returns_all_three():
    response = client.get("/quotes")
    assert response.status_code == 200
    assert len(response.json()) == 3


def test_get_quote_by_id():
    response = client.get("/quotes/1")
    assert response.status_code == 200
    assert response.json()["author"] == "Edsger W. Dijkstra"


def test_unknown_quote_returns_404():
    response = client.get("/quotes/999")
    assert response.status_code == 404
    assert response.json() == {"detail": "Quote not found"}


def test_non_numeric_id_returns_422():
    response = client.get("/quotes/abc")
    assert response.status_code == 422

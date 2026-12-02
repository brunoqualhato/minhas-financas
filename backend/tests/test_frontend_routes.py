import importlib

from fastapi.testclient import TestClient
import pytest


@pytest.mark.parametrize("path", ["/", "/financas", "/objetivos", "/ativos", "/alertas", "/proventos", "/documentos",
                                  "/fila", "/relatorios", "/historico", "/tesouro", "/configuracoes"])
def test_direct_frontend_routes_serve_spa(path, tmp_path, monkeypatch):
    main = importlib.import_module("app.main")
    (tmp_path / "index.html").write_text('<html lang="pt-BR"><title>Minhas Finanças</title></html>')
    monkeypatch.setattr(main, "frontend_dist", tmp_path)
    client = TestClient(main.app)
    try:
        response = client.get(path)
        assert response.status_code == 200
        assert "text/html" in response.headers["content-type"]
        assert "Minhas Finanças" in response.text
        assert "frame-ancestors 'none'" in response.headers["content-security-policy"]
    finally:
        client.close()


def test_spa_routes_do_not_mask_missing_api_static_or_unknown_urls(client):
    for path in ["/api/does-not-exist", "/nao-existe", "/assets/missing.js", "/objetivos/extra"]:
        assert client.get(path).status_code == 404
    client.cookies.clear()
    assert client.get("/objetivos").status_code == 200
    assert client.get("/api/goals").status_code == 401
    assert client.post("/api/goals/simulate", headers={"Origin": "https://invalid.example"}).status_code == 403

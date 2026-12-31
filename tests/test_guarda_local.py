"""O servidor recusa pedido de página aberta no navegador (CSRF e DNS rebinding)."""
from fastapi.testclient import TestClient

from hermes import celular
from hermes.api import criar_app


def test_pagina_de_fora_nao_alcanca_a_api(tmp_path, monkeypatch):
    app = criar_app(tmp_path / "hermes.db", {}, tmp_path / "sem_frontend")
    cliente = TestClient(app, base_url="http://127.0.0.1:8790")
    for fora in ({"Host": "site.example:8790"}, {"Origin": "https://site.example"}, {"Origin": "null"},
                 {"Origin": "http://127.0.0.1:1"}, {"Sec-Fetch-Site": "cross-site"}, {"Sec-Fetch-Site": "same-site"}):
        for metodo in ("GET", "POST"):
            assert cliente.request(metodo, "/api/saude", headers=fora).status_code == 403, (metodo, fora)
    for daqui in ({}, {"Host": "localhost:8790"},
                  {"Origin": "http://127.0.0.1:8790", "Sec-Fetch-Site": "same-origin"}):
        assert cliente.get("/api/saude", headers=daqui).status_code == 200, daqui
    # O celular entra pelo IP do Tailscale, e só enquanto o HERMES escuta nele.
    pelo_celular = TestClient(app, base_url="http://100.64.0.7:8790")
    assert pelo_celular.get("/api/saude").status_code == 403
    assert cliente.get("/api/endereco").json() == {"url": None}
    monkeypatch.setattr(celular, "_ip_atual", "100.64.0.7")
    assert pelo_celular.get("/api/saude").status_code == 200
    assert cliente.get("/api/endereco").json() == {"url": "http://100.64.0.7:8790"}


def test_escuta_padrao_so_neste_pc(monkeypatch):
    import importlib

    from hermes import config
    monkeypatch.delenv("HERMES_HOST", raising=False)
    assert importlib.reload(config).HOST == "127.0.0.1"

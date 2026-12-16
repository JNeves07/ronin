"""Testes da API da Swarmurai (modo simulado, offline e determinístico)."""
import os
import time

import pytest
from fastapi.testclient import TestClient


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    workdir = tmp_path_factory.mktemp("swarmurai-work")
    os.environ["SWARMURAI_WORKDIR"] = str(workdir)
    os.environ.pop("VERCEL", None)
    os.environ["SWARMURAI_DEMO"] = "1"

    import importlib

    from app import engine, main

    importlib.reload(engine)
    importlib.reload(main)
    main.swarmurai = engine.Swarmurai(workdir=str(workdir))
    with TestClient(main.app) as c:
        yield c


def _criar(client, **kw):
    corpo = {"titulo": "Corrigir bug da média", "prompt": "Corrija o bug e crie a função media", "agente": "simulado"}
    corpo.update(kw)
    return client.post("/api/tasks", json=corpo)


def _esperar_status(client, task_id, desejados, timeout=20):
    fim = time.time() + timeout
    ultimo = None
    while time.time() < fim:
        r = client.get(f"/api/tasks/{task_id}")
        ultimo = r.json()
        if ultimo["status"] in desejados:
            return ultimo
        time.sleep(0.25)
    raise AssertionError(f"status final inesperado: {ultimo}")


def test_health_e_status(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["ok"] is True

    r = client.get("/api/status")
    assert r.status_code == 200
    dados = r.json()
    assert "simulado" in dados["agentes_permitidos"]


def test_fluxo_simulado_completo(client):
    r = _criar(client)
    assert r.status_code == 201
    tarefa = r.json()
    assert tarefa["status"] == "na fila"

    r = client.post(f"/api/tasks/{tarefa['id']}/run")
    assert r.status_code == 200

    final = _esperar_status(client, tarefa["id"], {"concluida", "falhou"})
    assert final["status"] == "concluida", final["logs"]
    assert final["progresso"] == 100
    assert final["logs"]

    r = client.get(f"/api/tasks/{tarefa['id']}/diff")
    assert r.status_code == 200
    assert "media" in r.json()["diff"]

    r = client.post(f"/api/tasks/{tarefa['id']}/merge")
    assert r.status_code == 200
    assert r.json()["status"] == "mergeada"


def test_agente_real_bloqueado_na_demo(client):
    r = _criar(client, agente="opencode", repo_path=".")
    assert r.status_code == 400


def test_tarefa_inexistente_retorna_404(client):
    assert client.get("/api/tasks/inexistente").status_code == 404


def test_validacao_de_campos(client):
    r = client.post("/api/tasks", json={"titulo": "", "prompt": ""})
    assert r.status_code == 422

"""Ronin — painel para rodar agentes de código em paralelo, sem conflito."""
from __future__ import annotations

import logging
import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.engine import AGENTES_PERMITIDOS, Ronin, agentes_disponiveis, modo_demo

VERSAO = "0.1.0"
RAIZ = Path(__file__).resolve().parents[1]
FRONTEND = Path(os.getenv("FRONTEND_DIR", str(RAIZ / "frontend")))

log = logging.getLogger(__name__)
ronin = Ronin()


class TarefaIn(BaseModel):
    titulo: str = Field(min_length=1, max_length=120)
    prompt: str = Field(min_length=1, max_length=4000)
    agente: str = Field(default="simulado", max_length=30)
    repo_path: str = Field(default="", max_length=500)


def _erro(status_code: int, detalhe) -> JSONResponse:
    return JSONResponse(status_code=status_code, content=jsonable_encoder({"detail": detalhe}))


def criar_app() -> FastAPI:
    aplicacao = FastAPI(
        title="Ronin",
        description="Rode vários agentes de código ao mesmo tempo, cada um em sua branch/worktree, com logs, diff e merge.",
        version=VERSAO,
        docs_url="/api/docs",
        redoc_url="/api/redoc",
        openapi_url="/api/openapi.json",
    )

    @aplicacao.exception_handler(StarletteHTTPException)
    async def tratar_http(_: Request, exc: StarletteHTTPException):
        return _erro(exc.status_code, exc.detail)

    @aplicacao.exception_handler(RequestValidationError)
    async def tratar_validacao(_: Request, exc: RequestValidationError):
        return _erro(422, exc.errors())

    @aplicacao.middleware("http")
    async def cabecalhos(request: Request, call_next):
        try:
            resposta = await call_next(request)
        except Exception:
            log.exception("Erro em %s", request.url.path)
            resposta = _erro(500, "Erro interno no servidor.")
        resposta.headers["X-Content-Type-Options"] = "nosniff"
        resposta.headers["X-Frame-Options"] = "DENY"
        resposta.headers["Referrer-Policy"] = "no-referrer"
        if request.url.path.startswith("/api/"):
            resposta.headers["Cache-Control"] = "no-store"
            resposta.headers["X-Robots-Tag"] = "noindex"
        return resposta

    @aplicacao.get("/api/health", include_in_schema=False)
    def health():
        return {"ok": True, "demo": modo_demo(), "versao": VERSAO}

    @aplicacao.get("/api/status")
    def status():
        tarefas = ronin.listar()
        contagem: dict[str, int] = {}
        for t in tarefas:
            contagem[t.status] = contagem.get(t.status, 0) + 1
        return {
            "status": "ok", "versao": VERSAO, "demo": modo_demo(),
            "agentes": agentes_disponiveis(),
            "agentes_permitidos": sorted(AGENTES_PERMITIDOS),
            "total": len(tarefas), "por_status": contagem,
        }

    @aplicacao.get("/api/tasks")
    def listar_tarefas():
        return [t.resumo() for t in ronin.listar()]

    @aplicacao.post("/api/tasks", status_code=201)
    def criar_tarefa(body: TarefaIn):
        if body.agente not in AGENTES_PERMITIDOS:
            raise HTTPException(400, "Agente inválido. Use simulado, opencode, claude ou codex.")
        if body.agente != "simulado":
            if modo_demo():
                raise HTTPException(400, "A demo online roda só o agente simulado. Rode localmente para agentes reais.")
            if not os.getenv("RONIN_ALLOW_REAL_AGENTS"):
                raise HTTPException(400, "Agentes reais desativados. Defina RONIN_ALLOW_REAL_AGENTS=1 no servidor local.")
            if not body.repo_path.strip():
                raise HTTPException(400, "Informe repo_path (repositório git local) para agente real.")
        tarefa = ronin.criar(body.titulo, body.prompt, body.agente, body.repo_path)
        return tarefa.resumo()

    @aplicacao.get("/api/tasks/{task_id}")
    def detalhe_tarefa(task_id: str):
        try:
            return ronin.obter(task_id).detalhe()
        except KeyError:
            raise HTTPException(404, "Tarefa não encontrada.") from None

    @aplicacao.get("/api/tasks/{task_id}/stream")
    def stream_tarefa(task_id: str):
        try:
            tarefa = ronin.obter(task_id)
        except KeyError:
            raise HTTPException(404, "Tarefa não encontrada.") from None

        def gerar():
            for linha in ronin.eventos(tarefa):
                if linha == "__ping__":
                    yield ": ping\n\n"
                else:
                    seguro = linha.replace("\r", " ").replace("\n", " ")
                    yield f"data: {seguro}\n\n"

        return StreamingResponse(
            gerar(), media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )

    @aplicacao.post("/api/tasks/{task_id}/run")
    def executar_tarefa(task_id: str):
        try:
            tarefa = ronin.obter(task_id)
        except KeyError:
            raise HTTPException(404, "Tarefa não encontrada.") from None
        if tarefa.status == "executando":
            raise HTTPException(409, "Tarefa já está executando.")
        if tarefa.status in {"concluida", "mergeada"}:
            raise HTTPException(409, "Tarefa já concluída.")
        ronin.executar(tarefa)
        return tarefa.resumo()

    @aplicacao.post("/api/tasks/{task_id}/cancel")
    def cancelar_tarefa(task_id: str):
        try:
            tarefa = ronin.obter(task_id)
        except KeyError:
            raise HTTPException(404, "Tarefa não encontrada.") from None
        ronin.cancelar(tarefa)
        return tarefa.resumo()

    @aplicacao.get("/api/tasks/{task_id}/diff")
    def diff_tarefa(task_id: str):
        try:
            tarefa = ronin.obter(task_id)
        except KeyError:
            raise HTTPException(404, "Tarefa não encontrada.") from None
        return {"diff": ronin.diff(tarefa)}

    @aplicacao.post("/api/tasks/{task_id}/merge")
    def merge_tarefa(task_id: str):
        try:
            tarefa = ronin.obter(task_id)
        except KeyError:
            raise HTTPException(404, "Tarefa não encontrada.") from None
        try:
            mensagem = ronin.merge(tarefa)
        except ValueError as exc:
            raise HTTPException(409, str(exc)) from exc
        except RuntimeError as exc:
            raise HTTPException(409, str(exc)) from exc
        return {"status": tarefa.status, "mensagem": mensagem}

    @aplicacao.get("/", include_in_schema=False)
    def index():
        return FileResponse(FRONTEND / "index.html")

    if FRONTEND.exists():
        aplicacao.mount("/static", StaticFiles(directory=FRONTEND), name="static")

    return aplicacao


app = criar_app()

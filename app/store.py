"""Persistência leve das tarefas em JSON (sem banco externo).

Cada tarefa vira um arquivo ``<id>.json`` na pasta de trabalho. Escritas são
atômicas (arquivo temporário + rename) e tolerantes a falha: se o disco não
permitir gravar (por exemplo, filesystem somente leitura), a aplicação segue
em memória e apenas avisa no log.
"""
from __future__ import annotations

import json
import logging
import os
import threading
import time
from pathlib import Path
from typing import Any

log = logging.getLogger(__name__)


class LojaTarefas:
    """Guarda snapshots das tarefas em disco, um arquivo por tarefa."""

    def __init__(self, diretorio: Path) -> None:
        self.dir = diretorio
        self.dir.mkdir(parents=True, exist_ok=True)
        self._trava = threading.Lock()
        self._escritas: dict[str, float] = {}

    def _caminho(self, task_id: str) -> Path:
        seguro = "".join(c for c in task_id if c.isalnum() or c in "-_")
        return self.dir / f"{seguro or 'tarefa'}.json"

    def salvar(self, dados: dict[str, Any]) -> None:
        """Grava o snapshot sem bloquear quem chama (best-effort)."""
        task_id = str(dados.get("id", ""))
        agora = time.time()
        with self._trava:
            anterior = self._escritas.get(task_id, 0)
            if agora - anterior < 0.25:
                return
            self._escritas[task_id] = agora
        try:
            caminho = self._caminho(task_id)
            temporario = caminho.with_suffix(".tmp")
            temporario.write_text(json.dumps(dados, ensure_ascii=False), encoding="utf-8")
            os.replace(temporario, caminho)
        except OSError as exc:
            log.warning("Persistência indisponível (%s); seguindo em memória.", exc)

    def carregar_todas(self) -> list[dict[str, Any]]:
        """Lê todos os snapshots válidos, ignorando arquivos corrompidos."""
        resultado: list[dict[str, Any]] = []
        try:
            arquivos = sorted(self.dir.glob("*.json"))
        except OSError:
            return resultado
        for caminho in arquivos:
            try:
                dados = json.loads(caminho.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            if isinstance(dados, dict) and dados.get("id"):
                resultado.append(dados)
        return resultado

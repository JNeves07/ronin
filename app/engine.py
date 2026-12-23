"""Motor do Ronin: tarefas, workspaces isolados e execução de agentes.

Cada tarefa roda isolada: no modo real o agente trabalha numa git worktree;
no modo simulado (demo), numa cópia local de um projeto-semente, com snapshot
para gerar diff e merge sem depender do binário git (funciona até na Vercel).
"""
from __future__ import annotations

import difflib
import os
import queue
import re
import shutil
import subprocess
import tempfile
import threading
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path

AGENTES_REAIS = {
    "opencode": ["opencode", "run"],
    "claude": ["claude", "-p"],
    "codex": ["codex", "exec"],
}
AGENTES_PERMITIDOS = {"simulado", *AGENTES_REAIS}
STATUS = {"na fila", "executando", "concluida", "falhou", "cancelada", "mergeada"}

_ARQUIVOS_SEED = {
    "app.py": (
        '"""Aplicação de demonstração do Ronin."""\n\n\n'
        "def total(itens):\n    return sum(itens)\n\n\n"
        "def saudacao(nome):\n    return f'Olá, {nome}!'\n"
    ),
    "README.md": "# App de demonstração\n\nProjeto-semente criado pela Ronin para o modo simulado.\n",
}


def _git(cwd: Path, *args: str, timeout: int = 60) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git", "-C", str(cwd), *args],
        capture_output=True, text=True, timeout=timeout, check=False,
    )


def _git_ok(cwd: Path, *args: str) -> str:
    r = _git(cwd, *args)
    if r.returncode != 0:
        raise RuntimeError(f"git {' '.join(args[:2])} falhou: {r.stderr.strip()[:200]}")
    return r.stdout.strip()


def _log(texto: str) -> str:
    return f"[{time.strftime('%H:%M:%S')}] {texto}"


def _copiar(origem: Path, destino: Path) -> None:
    shutil.copytree(origem, destino, ignore=shutil.ignore_patterns(".git"))


@dataclass
class Task:
    titulo: str
    prompt: str
    agente: str = "simulado"
    repo_path: str = ""
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:8])
    status: str = "na fila"
    progresso: int = 0
    etapa: str = "Aguardando"
    logs: list[str] = field(default_factory=list)
    branch: str = ""
    workspace: str = ""
    snapshot: str = ""
    criado_em: float = field(default_factory=time.time)
    _proc: object = field(default=None, repr=False, compare=False)
    _trava: threading.Lock = field(default_factory=threading.Lock, repr=False, compare=False)
    _ouvintes: list = field(default_factory=list, repr=False, compare=False)
    _total_logs: int = field(default=0, repr=False, compare=False)
    _sujo: bool = field(default=True, repr=False, compare=False)

    def registrar(self, texto: str) -> None:
        with self._trava:
            self.logs.append(_log(texto))
            self._total_logs += 1
            self._sujo = True
            for fila in list(self._ouvintes):
                fila.put_nowait(self.logs[-1])

    def resumo(self) -> dict:
        return {
            "id": self.id, "titulo": self.titulo, "prompt": self.prompt,
            "agente": self.agente, "status": self.status,
            "progresso": self.progresso, "etapa": self.etapa,
            "branch": self.branch, "criado_em": self.criado_em,
        }

    def detalhe(self) -> dict:
        d = self.resumo()
        d["logs"] = list(self.logs)
        return d


class Ronin:
    """Coleção de tarefas persistida em disco, com execução em threads."""

    def __init__(self, workdir: str | None = None) -> None:
        self.base = Path(workdir or os.getenv("RONIN_WORKDIR") or Path(tempfile.gettempdir()) / "ronin-work")
        self.base.mkdir(parents=True, exist_ok=True)
        self.tasks: dict[str, Task] = {}
        self.lock = threading.Lock()
        self._seed: Path | None = None
        from app.store import LojaTarefas

        self.loja = LojaTarefas(self.base / "tasks")
        self._carregar_do_disco()

    def _carregar_do_disco(self) -> None:
        for dados in self.loja.carregar_todas():
            try:
                tarefa = Task(
                    titulo=str(dados.get("titulo", "")),
                    prompt=str(dados.get("prompt", "")),
                    agente=str(dados.get("agente", "simulado")),
                    repo_path=str(dados.get("repo_path", "")),
                    id=str(dados["id"]),
                    status=str(dados.get("status", "na fila")),
                    progresso=int(dados.get("progresso", 0) or 0),
                    etapa=str(dados.get("etapa", "")),
                    logs=[str(x) for x in dados.get("logs", [])],
                    branch=str(dados.get("branch", "")),
                    workspace=str(dados.get("workspace", "")),
                    snapshot=str(dados.get("snapshot", "")),
                    criado_em=float(dados.get("criado_em", time.time()) or time.time()),
                )
            except (KeyError, TypeError, ValueError):
                continue
            tarefa._total_logs = len(tarefa.logs)
            tarefa._sujo = False
            if tarefa.status == "executando":
                tarefa.status = "na fila"
                tarefa.etapa = "Aguardando"
            self.tasks[tarefa.id] = tarefa

    def _publicar(self, tarefa: Task) -> None:
        """Persiste o snapshot se a tarefa mudou desde a última gravação."""
        if getattr(tarefa, "_sujo", True):
            self.loja.salvar(self._snapshot(tarefa))
            tarefa._sujo = False

    def _snapshot(self, tarefa: Task) -> dict:
        dados = tarefa.detalhe()
        dados["repo_path"] = tarefa.repo_path
        dados["workspace"] = tarefa.workspace
        dados["snapshot"] = tarefa.snapshot
        return dados

    def _canal(self, tarefa: Task) -> queue.Queue:
        fila: queue.Queue = queue.Queue(maxsize=400)
        with tarefa._trava:
            tarefa._ouvintes.append(fila)
        return fila

    def _fechar_canal(self, tarefa: Task, fila: queue.Queue) -> None:
        with tarefa._trava:
            if fila in tarefa._ouvintes:
                tarefa._ouvintes.remove(fila)

    # -- projeto-semente do modo simulado ----------------------------------
    def _repositorio_semente(self) -> Path:
        if self._seed and self._seed.exists():
            return self._seed
        seed = self.base / "seed"
        seed.mkdir(parents=True, exist_ok=True)
        for rel, conteudo in _ARQUIVOS_SEED.items():
            alvo = seed / rel
            if not alvo.exists():
                alvo.write_text(conteudo, encoding="utf-8")
        self._seed = seed
        return seed

    # -- CRUD --------------------------------------------------------------
    def criar(self, titulo: str, prompt: str, agente: str, repo_path: str = "") -> Task:
        if agente not in AGENTES_PERMITIDOS:
            raise ValueError(f"Agente inválido: use um de {sorted(AGENTES_PERMITIDOS)}.")
        tarefa = Task(titulo=titulo.strip(), prompt=prompt.strip(), agente=agente, repo_path=repo_path.strip())
        tarefa.registrar(f"Tarefa criada para o agente {agente}.")
        with self.lock:
            self.tasks[tarefa.id] = tarefa
        self._publicar(tarefa)
        return tarefa

    def listar(self) -> list[Task]:
        with self.lock:
            return sorted(self.tasks.values(), key=lambda t: t.criado_em, reverse=True)

    def obter(self, task_id: str) -> Task:
        tarefa = self.tasks.get(task_id)
        if tarefa is None:
            raise KeyError(task_id)
        return tarefa

    def eventos(self, tarefa: Task):
        """Gera eventos SSE: histórico inicial + linhas novas ao vivo."""
        fila = self._canal(tarefa)
        try:
            with tarefa._trava:
                historico = list(tarefa.logs)
                indice = tarefa._total_logs
            for linha in historico:
                yield linha
            while True:
                try:
                    linha = fila.get(timeout=15)
                except queue.Empty:
                    yield "__ping__"
                    continue
                with tarefa._trava:
                    indice += 1
                yield linha
                if tarefa.status != "executando" and indice >= tarefa._total_logs:
                    return
        finally:
            self._fechar_canal(tarefa, fila)

    # -- execução ----------------------------------------------------------
    def executar(self, tarefa: Task) -> None:
        if tarefa.agente == "simulado":
            threading.Thread(target=self._rodar_simulado, args=(tarefa,), daemon=True).start()
        else:
            threading.Thread(target=self._rodar_real, args=(tarefa,), daemon=True).start()

    def cancelar(self, tarefa: Task) -> None:
        proc = tarefa._proc
        if proc is not None and getattr(proc, "poll", None) and proc.poll() is None:
            proc.terminate()
        if tarefa.status == "executando":
            tarefa.status = "cancelada"
            tarefa.etapa = "Cancelada"
            tarefa.registrar("Execução cancelada pelo usuário.")
            self._publicar(tarefa)

    def _preparar_simulado(self, tarefa: Task) -> Path:
        seed = self._repositorio_semente()
        destino = self.base / f"task-{tarefa.id}"
        snapshot = self.base / f"snap-{tarefa.id}"
        for caminho in (destino, snapshot):
            if caminho.exists():
                shutil.rmtree(caminho)
        _copiar(seed, destino)
        _copiar(destino, snapshot)
        tarefa.branch = f"ronin/{tarefa.id}"
        tarefa.workspace = str(destino)
        tarefa.snapshot = str(snapshot)
        return destino

    def _rodar_simulado(self, tarefa: Task) -> None:
        try:
            tarefa.status = "executando"
            tarefa.etapa = "Preparando workspace"
            tarefa.progresso = 10
            ws = self._preparar_simulado(tarefa)
            tarefa.registrar(f"Workspace isolado criado na branch {tarefa.branch} a partir da semente.")

            passos = [
                ("Analisando o pedido", 30, "Lendo a estrutura do projeto e o histórico recente."),
                ("Planejando a alteração", 45, "Escolhendo os arquivos certos para tocar."),
                ("Editando arquivos", 70, None),
                ("Verificando o resultado", 85, "Conferindo sintaxe e consistência das mudanças."),
                ("Registrando a alteração", 100, "Alterações registradas na branch da tarefa."),
            ]
            for etapa, progresso, mensagem in passos:
                if tarefa.status == "cancelada":
                    return
                tarefa.etapa = etapa
                tarefa.progresso = progresso
                tarefa._sujo = True
                self._publicar(tarefa)
                time.sleep(0.7)
                if etapa == "Editando arquivos":
                    self._editar_simulado(ws, tarefa)
                    mensagem = "Arquivos editados na branch isolada."
                tarefa.registrar(mensagem or etapa)
            tarefa.status = "concluida"
            tarefa.etapa = "Concluída"
            tarefa.progresso = 100
            tarefa.registrar("Agente simulado concluiu a tarefa. Confira o diff e faça o merge.")
            tarefa._sujo = True
            self._publicar(tarefa)
        except Exception as exc:  # noqa: BLE001 - vira status visível, não derruba o servidor
            tarefa.status = "falhou"
            tarefa.etapa = "Falhou"
            tarefa.registrar(f"Erro: {exc}")
            tarefa._sujo = True
            self._publicar(tarefa)

    def _editar_simulado(self, ws: Path, tarefa: Task) -> None:
        prompt = tarefa.prompt.lower()
        titulo_slug = re.sub(r"[^a-z0-9]+", "_", tarefa.titulo.lower()).strip("_")[:40] or "feature"
        if "readme" in prompt or "document" in prompt:
            alvo = ws / "README.md"
            alvo.write_text(
                alvo.read_text(encoding="utf-8") + f"\n## {tarefa.titulo}\n\n{tarefa.prompt}\n",
                encoding="utf-8",
            )
        elif "teste" in prompt or "test" in prompt:
            (ws / "test_app.py").write_text(
                '"""Testes gerados pelo agente simulado."""\n'
                "from app import total, saudacao\n\n\n"
                "def test_total():\n    assert total([1, 2, 3]) == 6\n\n\n"
                "def test_saudacao():\n    assert saudacao('Ronin').startswith('Olá')\n",
                encoding="utf-8",
            )
        elif "bug" in prompt or "corre" in prompt or "fix" in prompt:
            (ws / "app.py").write_text(
                '"""Aplicação de demonstração do Ronin."""\n\n\n'
                "def total(itens):\n    return sum(itens)\n\n\n"
                "def saudacao(nome):\n    return f'Olá, {nome}!'\n\n\n"
                "def media(itens):\n    valores = list(itens)\n    return sum(valores) / len(valores) if valores else 0.0\n",
                encoding="utf-8",
            )
        else:
            (ws / f"{titulo_slug}.py").write_text(
                f'"""{tarefa.titulo}.\n\n{tarefa.prompt}\n"""\n\n\n'
                f"def {titulo_slug}():\n    \"\"\"Implementação gerada pelo agente simulado.\"\"\"\n    return True\n",
                encoding="utf-8",
            )

    def _rodar_real(self, tarefa: Task) -> None:
        try:
            binario, *args = AGENTES_REAIS[tarefa.agente]
            if shutil.which(binario) is None:
                raise RuntimeError(f"Binário '{binario}' não encontrado neste ambiente.")
            repo = Path(tarefa.repo_path)
            if not repo.is_dir() or _git(repo, "rev-parse", "--git-dir").returncode != 0:
                raise RuntimeError("repo_path precisa ser um repositório git existente no servidor.")
            tarefa.branch = f"ronin/{tarefa.id}"
            wt = self.base / f"wt-{tarefa.id}"
            r = _git(repo, "worktree", "add", "-b", tarefa.branch, str(wt), "HEAD")
            if r.returncode != 0:
                raise RuntimeError(r.stderr.strip()[:300])
            tarefa.workspace = str(wt)
            tarefa.status = "executando"
            tarefa.etapa = f"Agente {tarefa.agente} trabalhando"
            tarefa.progresso = 25
            tarefa.registrar(f"Worktree criada em {wt}. Iniciando {binario} {' '.join(args)}.")
            proc = subprocess.Popen(
                [binario, *args, tarefa.prompt], cwd=str(wt),
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
            )
            tarefa._proc = proc
            assert proc.stdout is not None
            for linha in proc.stdout:
                if tarefa.status == "cancelada":
                    break
                tarefa.registrar(linha.rstrip())
                tarefa.progresso = min(95, tarefa.progresso + 2)
            proc.wait(timeout=60)
            if tarefa.status == "cancelada":
                return
            if proc.returncode != 0:
                raise RuntimeError(f"Agente encerrou com código {proc.returncode}.")
            tarefa.progresso = 100
            tarefa.status = "concluida"
            tarefa.etapa = "Concluída"
            tarefa.registrar("Agente concluiu. Confira o diff e faça o merge.")
        except Exception as exc:  # noqa: BLE001
            if tarefa.status != "cancelada":
                tarefa.status = "falhou"
                tarefa.etapa = "Falhou"
                tarefa.registrar(f"Erro: {exc}")

    # -- diff e merge --------------------------------------------------------
    def _arquivos_de(self, raiz: Path) -> dict[str, str]:
        resultado: dict[str, str] = {}
        if not raiz.exists():
            return resultado
        for caminho in sorted(raiz.rglob("*")):
            if caminho.is_file() and ".git" not in caminho.parts:
                rel = caminho.relative_to(raiz).as_posix()
                resultado[rel] = caminho.read_text(encoding="utf-8", errors="replace")
        return resultado

    def diff(self, tarefa: Task) -> str:
        if tarefa.agente != "simulado" or not tarefa.workspace:
            if tarefa.workspace:
                return _git(Path(tarefa.workspace), "diff", "HEAD").stdout
            return ""
        antes = self._arquivos_de(Path(tarefa.snapshot)) if tarefa.snapshot else {}
        depois = self._arquivos_de(Path(tarefa.workspace))
        partes: list[str] = []
        for rel in sorted(set(antes) | set(depois)):
            antigo = antes.get(rel, "").splitlines(keepends=True)
            novo = depois.get(rel, "").splitlines(keepends=True)
            if antigo != novo:
                partes.extend(difflib.unified_diff(antigo, novo, fromfile=f"a/{rel}", tofile=f"b/{rel}"))
        return "".join(partes)

    def merge(self, tarefa: Task) -> str:
        if tarefa.status != "concluida":
            raise ValueError("Só é possível fazer merge de tarefa concluída.")
        if tarefa.agente != "simulado":
            raise RuntimeError("Merge de agente real roda no repositório de origem (use o botão no seu ambiente local).")
        seed = self._repositorio_semente()
        ws = Path(tarefa.workspace)
        for rel, conteudo in self._arquivos_de(ws).items():
            destino = seed / rel
            destino.parent.mkdir(parents=True, exist_ok=True)
            destino.write_text(conteudo, encoding="utf-8")
        tarefa.status = "mergeada"
        tarefa.etapa = "Mergeada"
        tarefa.registrar("Merge concluído na branch principal do workspace de demonstração.")
        tarefa._sujo = True
        self._publicar(tarefa)
        return "Merge concluído."


def agentes_disponiveis() -> dict[str, bool]:
    return {nome: shutil.which(binario) is not None for nome, (binario, *_) in AGENTES_REAIS.items()}


def modo_demo() -> bool:
    return os.getenv("RONIN_DEMO", "").strip().lower() in {"1", "true", "yes"} or bool(os.getenv("VERCEL"))

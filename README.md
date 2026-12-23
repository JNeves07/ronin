<div align="center">

<img src="docs/logo-ronin.svg" width="230" alt="Ronin, logo do ronin de chapéu de palha com katana e lua dourada" />

# Ronin

**Run a fleet of AI coding agents in parallel, each in its own branch, with live logs, diffs and one-click merge.**

Rode vários agentes de código ao mesmo tempo, sem eles pisarem no trabalho uns dos outros.

[![CI](https://github.com/JNeves07/ronin/actions/workflows/ci.yml/badge.svg)](https://github.com/JNeves07/ronin/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
![Python 3.12+](https://img.shields.io/badge/Python-3.12%2B-3776AB)
[![Demo online](https://img.shields.io/badge/demo-ronin.vercel.app-22D3EE)](https://ronin.vercel.app)

![Demo do Ronin: lançando uma missão, acompanhando os logs e revisando o diff](docs/demo.gif)

**[Demo online](https://ronin.vercel.app) · [Documentação da API](https://ronin.vercel.app/api/docs)**

</div>

## O problema

Cada agente de código (OpenCode, Claude Code, Codex) edita a sua árvore de arquivos. Rodar três ao mesmo tempo na mesma pasta vira conflito, arquivo sobrescrito e bagunça no git.

## A solução

A Ronin cuida do isolamento para você:

1. Você lança uma missão com um pedido em linguagem natural.
2. Cada missão ganha um espaço isolado: uma **worktree** (agentes reais) ou uma cópia isolada na própria branch (modo simulado).
3. O agente trabalha sozinho ali dentro, com logs ao vivo no painel.
4. Quando termina, você revisa o **diff** e faz **merge** com um clique, ou descarta.

Resultado: dá para paralelizar correções, features e refatorações sem medo de conflito. E tudo com a sua própria assinatura ou chave dos agentes, sem intermediário.

## Quickstart

### Demo online (zero instalação)

A demo pública roda o **agente simulado**: ele cria um projeto de exemplo no servidor e faz alterações reais nele, com diff e merge de verdade. Clique em **Lançar agente**, depois em **Executar**, e acompanhe os logs.

### Local, com agentes reais

Requisitos: Python 3.12+ e, para agentes reais, os CLIs do [OpenCode](https://opencode.ai), [Claude Code](https://claude.com/product/claude-code) ou [Codex](https://openai.com/codex/) instalados e no PATH.

```bash
git clone https://github.com/JNeves07/ronin.git
cd ronin
python -m venv .venv
# Windows: .venv\Scripts\activate | Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
set RONIN_ALLOW_REAL_AGENTS=1        # Windows (PowerShell: $env:RONIN_ALLOW_REAL_AGENTS=1)
export RONIN_ALLOW_REAL_AGENTS=1     # Linux/macOS
python -m uvicorn app.main:app --port 8000
```

Abra **http://localhost:8000**, crie uma missão, informe o caminho de um repositório git local, escolha o agente e clique em **Executar**.

Sem variáveis, o Ronin sobe em modo simulado, perfeito para conhecer o painel sem custo.

## Agentes suportados

| Agente | Comando executado | Observação |
|---|---|---|
| Simulado | (interno, sem CLI) | Demo: edita um projeto-semente, gera diff e merge reais. Funciona até na Vercel. |
| OpenCode | `opencode run "<prompt>"` | Requer o CLI no PATH. |
| Claude Code | `claude -p "<prompt>"` | Requer login/assinatura ativa. |
| Codex | `codex exec "<prompt>"` | Requer login/API configurada. |

## API

| Método | Rota | O que faz |
|---|---|---|
| GET | `/api/health` | Healthcheck com modo demo |
| GET | `/api/status` | Agentes disponíveis no servidor e contadores |
| GET | `/api/tasks` | Lista as tarefas |
| POST | `/api/tasks` | Cria uma missão |
| POST | `/api/tasks/{id}/run` | Executa o agente da missão |
| GET | `/api/tasks/{id}/stream` | Logs ao vivo via SSE (histórico + linhas novas) |
| POST | `/api/tasks/{id}/cancel` | Cancela a execução |
| GET | `/api/tasks/{id}/diff` | Diff unificado das alterações |
| POST | `/api/tasks/{id}/merge` | Faz merge para a branch principal |
| GET | `/api/docs` | Swagger UI |

## Segurança

- Nenhum comando é montado com string vinda do usuário: tudo roda como lista de argumentos.
- Agentes reais ficam **desligados por padrão** e exigem `RONIN_ALLOW_REAL_AGENTS=1` explícito no servidor local.
- A demo online só permite o agente simulado.
- Sem contas, sem cookies, sem telemetria.

## Roadmap

- [x] MVP: painel do Ronin, agente simulado, agentes reais em worktree, logs, diff e merge
- [x] Streaming de logs em tempo real (SSE)
- [x] Persistência das missões em disco (JSON por tarefa)
- [ ] App desktop (Tauri) e atalhos de teclado
- [ ] Uma missão, vários agentes disputando a melhor solução (modo torneio)

## Contribuindo

1. Faça um fork e crie uma branch: `git checkout -b feat/minha-melhoria`
2. Rode os testes: `python -m pytest -q` e o lint: `python -m ruff check .`
3. Abra o PR contando o que mudou e por quê.

## Licença

MIT. Veja [LICENSE](LICENSE).

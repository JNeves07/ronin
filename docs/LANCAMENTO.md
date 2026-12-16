# Kit de lançamento da Swarmurai

Textos prontos para copiar e colar. Ordem sugerida pensada para um projeto solo: primeiro valida em comunidade técnica, depois amplia.

## Pitch em uma linha

- EN: Run a fleet of AI coding agents in parallel, each in its own branch, with live logs, diffs and one-click merge.
- PT: Rode vários agentes de código ao mesmo tempo, cada um na sua branch, com logs ao vivo, diff e merge.

## Cronograma sugerido

| Quando | Canal | Objetivo |
|---|---|---|
| Dia 0 | Release `v0.1.0` no GitHub | Marco público e link único para divulgar |
| Dia 1 (terça a quinta, 9h às 11h ET) | Show HN | Primeiros usuários técnicos e feedback |
| Dia 1 (à noite) | Post com o GIF no X | Alcance rápido e compartilhamentos |
| Dia 2 | Reddit (r/ClaudeCode, r/SideProject) | Comunidade direto ao tema |
| Dia 3 (00:01 PT) | Product Hunt | Pico de tráfego com a fila agendada |
| Semana 1 | PRs em listas "awesome" | Descoberta contínua por busca |
| Contínuo | Responder toda pergunta em até 1h | Conversão de visitante em estrela |

## Show HN (Hacker News)

Título recomendado:

```
Show HN: Swarmurai, run OpenCode/Claude/Codex agents in parallel worktrees
```

Texto:

```
Hi HN, I built Swarmurai because running three coding agents in the same folder turns into merge hell.

Swarmurai gives each task an isolated workspace (a git worktree for real agents), streams live logs, shows the diff for review, and merges with one click. It works with OpenCode, Claude Code and Codex, using your own CLI logins, and it is free and self-hosted.

There is a zero-install demo with a simulated agent (real edits, real diff, real merge on a sample project), so you can feel the flow in 30 seconds: https://swarmurai.vercel.app

Repo: https://github.com/JNeves07/swarmurai

I would love feedback on two things: (1) what breaks first in your multi-agent workflow, and (2) whether you prefer the results as branches or as pull requests.
```

## Product Hunt

- Nome: Swarmurai
- Tagline (até 60 caracteres): Parallel AI coding agents, zero branch conflicts
- Descrição:

```
Running several coding agents at once usually ends in overwritten files and merge conflicts. Swarmurai isolates every task in its own worktree or branch, streams live logs, and gives you the diff to review before merging.

Works with OpenCode, Claude Code and Codex using your own logins. Free, open source, self-hosted. Try the live demo with the simulated agent, no install needed.
```

- Primeiro comentário do maker:

```
Hi hunters, I am João Marcelo, a full-stack dev from Brazil. I built Swarmurai after losing work twice when two agents edited the same project at the same time.

The demo above runs a simulated agent end to end (edit, diff, merge) right in your browser. Locally, Swarmurai drives the real CLIs (OpenCode, Claude Code, Codex) in git worktrees.

Happy to answer anything: architecture, worktree strategy, or what is coming next (SSE streaming and a desktop app are on the roadmap).
```

Ordem da galeria: 1) mascote pixel do ronin (`docs/swarmurai-pixel.png`), 2) GIF da demo, 3) print do board do Swarmurai, 4) print do diff.

## X (Twitter), thread curta

Post 1:

```
I kept losing code when two AI agents edited the same project at once.

So I built Swarmurai: launch OpenCode, Claude and Codex in parallel, each in its own isolated branch, review the diff, merge in one click.

Demo (no install): https://swarmurai.vercel.app
Open source: https://github.com/JNeves07/swarmurai

[anexe o GIF]
```

Post 2:

```
How it works:
1. You describe the task
2. Each agent gets an isolated workspace
3. Live logs while it works
4. You review the diff and merge

No overwrites. No merge hell. Your own agent subscriptions.
```

Post 3:

```
It is MIT licensed and focused on one job: parallel agents without conflicts.

Stars and feedback help a solo dev more than you think. What would you run in parallel first?
```

## Reddit (versão curta, adaptar ao subreddit)

```
Title: I built a panel to run OpenCode / Claude Code / Codex in parallel, each in its own worktree

Body: Running agents in the same folder caused overwritten files more than once, so I built Swarmurai: one dashboard, each task isolated in a branch/worktree, live logs, diff review and one-click merge.

Live demo with a simulated agent (real edits, diff and merge, no install): https://swarmurai.vercel.app
Source (MIT): https://github.com/JNeves07/swarmurai

Curious how others here parallelize agents today. What works and what breaks?
```

## Vídeo de 30 segundos (roteiro de cenas)

1. (0 a 5s) Board vazio e o formulário "Nova missão". Texto na tela: "3 agentes. 1 projeto. Zero conflito."
2. (5 a 12s) Digitando o pedido e clicando em "Lançar agente".
3. (12 a 20s) Drawer de logs rodando: workspace isolado, lendo estrutura, editando arquivos.
4. (20 a 27s) Aba Diff com as linhas verdes da alteração.
5. (27 a 30s) Fechando com o endereço da demo e do GitHub.

O GIF atual do README já cobre as cenas 1, 3 e 4. Para o vídeo, grave a tela com os mesmos passos, sem cortes, em velocidade normal.

## Listas "awesome" (PRs de descoberta contínua)

Alvos típicos: listas de ferramentas para agentes de IA, de OpenCode e de devtools. Para cada uma:

1. Fork, ache a seção certa (Agents, Orchestration ou Utilities) e a ordem alfabética.
2. Adicione uma linha no formato da lista:

```
- [Swarmurai](https://github.com/JNeves07/swarmurai) - Run OpenCode, Claude Code and Codex agents in parallel worktrees with live logs, diffs and one-click merge.
```

3. Mensagem do PR: "Add Swarmurai, an open-source panel for parallel coding agents. Demo online, MIT licensed."

## FAQ honesto

**Qual a diferença para o Orca?**
O Orca é um IDE completo para orquestrar agentes. A Swarmurai é um painel web leve, focado em uma coisa: lançar missões paralelas em worktrees, ver logs e diffs, e fazer merge. Roda com um `uvicorn`, sem app desktop.

**Preciso pagar algo?**
Não. A Swarmurai é MIT e gratuita. Os agentes reais usam os CLIs e assinaturas que você já tem.

**É seguro rodar agentes reais?**
Eles ficam desligados por padrão. Para ligar, defina `SWARMURAI_ALLOW_REAL_AGENTS=1` no seu servidor local. Nada roda com `shell=True` a partir do texto do prompt, tudo é lista de argumentos com timeout.

**Funciona no Windows?**
Sim. O modo simulado roda em qualquer lugar, inclusive na demo online. Os agentes reais usam os CLIs instalados na sua máquina.

## Primeiras 4 horas de cada post

- Fique online e responda todo comentário em até 1 hora.
- Pergunte o que a pessoa roda em paralelo hoje, colete os casos de uso.
- Só peça a estrela depois de entregar valor na resposta, nunca como primeira frase.
- Anote dúvidas repetidas: elas viram seção nova no README e próximo post.

## Métricas para acompanhar

- Estrelas por dia e origem (HN, Product Hunt, X, Reddit)
- Clones e visualizações do repositório (aba Insights)
- Cliques na demo online
- Issues e PRs abertos por strangers (sinal forte de adoção)

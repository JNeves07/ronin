"use strict";

const $ = (sel, root = document) => root.querySelector(sel);
const $$ = (sel, root = document) => [...root.querySelectorAll(sel)];

const ROTULO_STATUS = {
  "na fila": "Na fila",
  executando: "Executando",
  concluida: "Concluída",
  falhou: "Falhou",
  cancelada: "Cancelada",
  mergeada: "Mergeada",
};

let drawerTaskId = null;
let drawerAba = "logs";
let fonteEventos = null;
let linhasDrawer = [];

function esc(texto) {
  return String(texto ?? "").replace(/[&<>"']/g, (c) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  }[c]));
}

async function api(caminho, opcoes = {}) {
  const resposta = await fetch(caminho, {
    headers: { "Content-Type": "application/json" },
    ...opcoes,
  });
  const texto = await resposta.text();
  let corpo = null;
  try { corpo = texto ? JSON.parse(texto) : null; } catch { corpo = null; }
  if (!resposta.ok) {
    const detalhe = corpo && corpo.detail ? corpo.detail : `Erro ${resposta.status}`;
    throw new Error(typeof detalhe === "string" ? detalhe : "Confira os campos e tente de novo.");
  }
  return corpo;
}

function toast(mensagem, erro = false) {
  const el = document.createElement("div");
  el.className = "toast" + (erro ? " toast-erro" : "");
  el.textContent = mensagem;
  $("#toasts").append(el);
  setTimeout(() => el.remove(), 4200);
}

function colunaDe(tarefa) {
  if (tarefa.status === "na fila") return "na fila";
  if (tarefa.status === "executando") return "executando";
  if (tarefa.status === "concluida") return "concluida";
  return "outras";
}

function cartao(tarefa) {
  const agenteClasse = "bag-" + tarefa.agente;
  const botoes = [];
  if (tarefa.status === "na fila" || tarefa.status === "falhou") {
    botoes.push(`<button class="btn btn-mini btn-accent" data-acao="run" data-id="${tarefa.id}">Executar</button>`);
  }
  if (tarefa.status === "executando") {
    botoes.push(`<button class="btn btn-mini" data-acao="cancel" data-id="${tarefa.id}">Cancelar</button>`);
  }
  if (tarefa.status === "concluida" || tarefa.status === "mergeada") {
    botoes.push(`<button class="btn btn-mini" data-acao="logs" data-id="${tarefa.id}">Logs</button>`);
    botoes.push(`<button class="btn btn-mini" data-acao="diff" data-id="${tarefa.id}">Diff</button>`);
  }
  if (tarefa.status === "concluida") {
    botoes.push(`<button class="btn btn-mini btn-accent" data-acao="merge" data-id="${tarefa.id}">Merge</button>`);
  }
  return `
  <article class="card">
    <h4 class="card-titulo">${esc(tarefa.titulo)}</h4>
    <p class="card-prompt">${esc(tarefa.prompt)}</p>
    <div class="badges">
      <span class="badge ${agenteClasse}">${esc(tarefa.agente)}</span>
      <span class="badge st-${esc(tarefa.status)}">${esc(ROTULO_STATUS[tarefa.status] || tarefa.status)}</span>
      ${tarefa.branch ? `<span class="badge">${esc(tarefa.branch)}</span>` : ""}
    </div>
    <div class="barra" aria-hidden="true"><i style="width:${Number(tarefa.progresso) || 0}%"></i></div>
    <p class="etapa">${esc(tarefa.etapa || "")} · ${Number(tarefa.progresso) || 0}%</p>
    <div class="card-acoes">${botoes.join("")}</div>
  </article>`;
}

async function carregarTarefas() {
  try {
    const tarefas = await api("/api/tasks");
    const porColuna = new Map();
    for (const t of tarefas) {
      const col = colunaDe(t);
      if (!porColuna.has(col)) porColuna.set(col, []);
      porColuna.get(col).push(t);
    }
    $$(".col").forEach((col) => {
      const chave = col.dataset.status;
      const lista = porColuna.get(chave) || [];
      col.querySelector("[data-count]").textContent = String(lista.length);
      col.querySelector("[data-list]").innerHTML = lista.map(cartao).join("");
    });
    $("#vazio").hidden = tarefas.length > 0;

    const executando = tarefas.filter((t) => t.status === "executando").length;
    const concluidas = tarefas.filter((t) => t.status === "concluida" || t.status === "mergeada").length;
    $("#topStats").innerHTML =
      `<span class="pill"><strong>${tarefas.length}</strong> missões</span>` +
      `<span class="pill"><strong>${executando}</strong> executando</span>` +
      `<span class="pill"><strong>${concluidas}</strong> concluídas</span>`;

    if (drawerTaskId) await atualizarDrawer();
  } catch (erro) {
    // Mantém a última tela; o aviso aparece no toast de ações.
    console.warn("Falha ao carregar tarefas:", erro);
  }
}

async function atualizarDrawer() {
  if (!drawerTaskId) return;
  try {
    if (drawerAba === "logs") {
      const d = await api(`/api/tasks/${drawerTaskId}`);
      $("#drawerTitulo").textContent = d.titulo;
      $("#drawerMeta").textContent = `${d.agente} · ${ROTULO_STATUS[d.status] || d.status} · ${d.etapa}`;
      linhasDrawer = d.logs || [];
      $("#drawerConteudo").textContent = linhasDrawer.join("\n") || "Sem logs ainda.";
    } else {
      const d = await api(`/api/tasks/${drawerTaskId}/diff`);
      $("#drawerConteudo").textContent = d.diff || "Nenhuma alteração registrada ainda.";
    }
  } catch (erro) {
    toast(erro.message, true);
  }
}

function conectarStream(id) {
  if (fonteEventos) {
    fonteEventos.close();
    fonteEventos = null;
  }
  if (drawerAba !== "logs" || !("EventSource" in window)) return;
  try {
    fonteEventos = new EventSource(`/api/tasks/${id}/stream`);
    fonteEventos.onmessage = (evento) => {
      if (evento.data) {
        linhasDrawer.push(evento.data);
        const caixa = $("#drawerConteudo");
        caixa.textContent = linhasDrawer.join("\n");
        caixa.scrollTop = caixa.scrollHeight;
      }
    };
    fonteEventos.onerror = () => {
      if (fonteEventos) {
        fonteEventos.close();
        fonteEventos = null;
      }
    };
  } catch {
    fonteEventos = null;
  }
}

function abrirDrawer(id, aba = "logs") {
  drawerTaskId = id;
  drawerAba = aba;
  linhasDrawer = [];
  if (fonteEventos) {
    fonteEventos.close();
    fonteEventos = null;
  }
  $$(".aba").forEach((b) => b.setAttribute("aria-selected", String(b.dataset.aba === aba)));
  $("#drawer").hidden = false;
  $("#overlay").hidden = false;
  atualizarDrawer();
  conectarStream(id);
}

function fecharDrawer() {
  drawerTaskId = null;
  if (fonteEventos) {
    fonteEventos.close();
    fonteEventos = null;
  }
  $("#drawer").hidden = true;
  $("#overlay").hidden = true;
}

async function acao(qual, id) {
  try {
    if (qual === "run") {
      await api(`/api/tasks/${id}/run`, { method: "POST" });
      toast("Agente em execução. Acompanhe os logs.");
    } else if (qual === "cancel") {
      await api(`/api/tasks/${id}/cancel`, { method: "POST" });
      toast("Execução cancelada.");
    } else if (qual === "merge") {
      const r = await api(`/api/tasks/${id}/merge`, { method: "POST" });
      toast(r.mensagem || "Merge concluído.");
    } else if (qual === "logs") {
      abrirDrawer(id, "logs");
      return;
    } else if (qual === "diff") {
      abrirDrawer(id, "diff");
      return;
    }
    await carregarTarefas();
  } catch (erro) {
    toast(erro.message, true);
    await carregarTarefas();
  }
}

$("#formNova").addEventListener("submit", async (evento) => {
  evento.preventDefault();
  const corpo = {
    titulo: $("#titulo").value.trim(),
    prompt: $("#prompt").value.trim(),
    agente: $("#agente").value,
    repo_path: $("#repoPath").value.trim(),
  };
  try {
    const tarefa = await api("/api/tasks", { method: "POST", body: JSON.stringify(corpo) });
    evento.target.reset();
    $("#campoRepo").hidden = $("#agente").value !== "simulado";
    toast("Missão criada. Clique em Executar para lançar o agente.");
    await carregarTarefas();
    if (tarefa && tarefa.id) abrirDrawer(tarefa.id, "logs");
  } catch (erro) {
    toast(erro.message, true);
  }
});

$("#agente").addEventListener("change", (evento) => {
  $("#campoRepo").hidden = evento.target.value === "simulado";
});

document.addEventListener("click", (evento) => {
  const botao = evento.target.closest("[data-acao]");
  if (botao) acao(botao.dataset.acao, botao.dataset.id);
});

$$(".aba").forEach((botao) => {
  botao.addEventListener("click", () => {
    drawerAba = botao.dataset.aba;
    $$(".aba").forEach((b) => b.setAttribute("aria-selected", String(b === botao)));
    if (fonteEventos) {
      fonteEventos.close();
      fonteEventos = null;
    }
    atualizarDrawer();
    if (drawerTaskId) conectarStream(drawerTaskId);
  });
});

$("#fecharDrawer").addEventListener("click", fecharDrawer);
$("#overlay").addEventListener("click", fecharDrawer);
document.addEventListener("keydown", (evento) => {
  if (evento.key === "Escape") fecharDrawer();
});

carregarTarefas();
setInterval(carregarTarefas, 1800);

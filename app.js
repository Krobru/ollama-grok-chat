/* IA privée BF Alliance — interface de chat pour Ollama */
(() => {
  "use strict";

  const STORAGE_KEY = "bfa-ollama-chat-v1";
  const DEFAULT_SYSTEM =
    "Tu es l’assistant privé de BF Alliance. Tu es utile, précis et concis. Tu tutoies l’utilisateur et tu réponds en français, sauf si on te parle dans une autre langue.";

  const ICONS = {
    user: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><circle cx="12" cy="8" r="3.2"/><path d="M5.5 19c1.2-3 3.5-4.5 6.5-4.5s5.3 1.5 6.5 4.5"/></svg>',
    assistant: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><circle cx="12" cy="12" r="6.2"/><circle cx="12" cy="12" r="1.6" fill="currentColor" stroke="none"/><path d="M12 3.2v2.2M12 18.6v2.2M3.2 12h2.2M18.6 12h2.2"/></svg>',
    copy: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="9" y="9" width="11" height="11" rx="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/></svg>',
    regen: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M21 12a9 9 0 1 1-2.6-6.3"/><path d="M21 4v6h-6"/></svg>',
    pencil: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 20h9"/><path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4z"/></svg>',
    trash: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M4 7h16M9 7V5a1 1 0 0 1 1-1h4a1 1 0 0 1 1 1v2M10 11v6M14 11v6M6 7l1 13a1 1 0 0 0 1 1h8a1 1 0 0 0 1-1l1-13"/></svg>',
  };

  const els = {
    body: document.body,
    sidebar: document.getElementById("sidebar"),
    backdrop: document.getElementById("sidebar-backdrop"),
    convList: document.getElementById("conv-list"),
    btnNew: document.getElementById("btn-new"),
    btnMenu: document.getElementById("btn-menu"),
    btnSettings: document.getElementById("btn-settings"),
    modelSelect: document.getElementById("model-select"),
    status: document.getElementById("status"),
    emptyState: document.getElementById("empty-state"),
    emptyComposer: document.getElementById("empty-composer"),
    messages: document.getElementById("messages"),
    dock: document.getElementById("dock"),
    dockComposer: document.getElementById("dock-composer"),
    composer: document.getElementById("composer"),
    prompt: document.getElementById("prompt"),
    btnSend: document.getElementById("btn-send"),
    btnStop: document.getElementById("btn-stop"),
    overlay: document.getElementById("settings-overlay"),
    setUrl: document.getElementById("set-url"),
    setSystem: document.getElementById("set-system"),
    setTemp: document.getElementById("set-temp"),
    tempVal: document.getElementById("temp-val"),
    btnSettingsSave: document.getElementById("btn-settings-save"),
    btnSettingsCancel: document.getElementById("btn-settings-cancel"),
  };

  let state = loadState();
  let abortCtl = null;
  let streaming = false;

  function defaultState() {
    return {
      settings: {
        ollamaUrl: "",
        systemPrompt: DEFAULT_SYSTEM,
        temperature: 0.7,
        model: "qwen2.5:7b",
      },
      conversations: [],
      currentId: null,
    };
  }

  function loadState() {
    try {
      const raw = localStorage.getItem(STORAGE_KEY);
      if (!raw) return defaultState();
      const parsed = JSON.parse(raw);
      const base = defaultState();
      return {
        settings: { ...base.settings, ...(parsed.settings || {}) },
        conversations: Array.isArray(parsed.conversations) ? parsed.conversations : [],
        currentId: parsed.currentId || null,
      };
    } catch {
      return defaultState();
    }
  }

  function saveState() {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(state));
  }

  function currentConv() {
    return state.conversations.find((c) => c.id === state.currentId) || null;
  }

  function baseUrl() {
    const u = (state.settings.ollamaUrl || "").trim().replace(/\/+$/, "");
    return u || "";
  }

  function api(path) {
    return `${baseUrl()}${path}`;
  }

  function uid() {
    return `${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 8)}`;
  }

  function setStatus(kind, text) {
    els.status.className = kind || "";
    els.status.querySelector(".label").textContent = text;
  }

  /* ——— Markdown (échappé, sans dépendance) ——— */
  function escapeHtml(s) {
    return String(s)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function inlineMd(text) {
    let s = escapeHtml(text);
    s = s.replace(/`([^`]+)`/g, "<code>$1</code>");
    s = s.replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>");
    s = s.replace(/__([^_]+)__/g, "<strong>$1</strong>");
    s = s.replace(/(^|[^\w*])\*([^*]+)\*(?!\*)/g, "$1<em>$2</em>");
    s = s.replace(/(^|[^\w_])_([^_]+)_(?!_)/g, "$1<em>$2</em>");
    s = s.replace(/~~([^~]+)~~/g, "<del>$1</del>");
    s = s.replace(
      /\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)/g,
      '<a href="$2" target="_blank" rel="noopener noreferrer">$1</a>'
    );
    return s;
  }

  function renderMarkdown(src) {
    const fences = [];
    let text = String(src || "").replace(/\r\n/g, "\n");
    text = text.replace(/```([^\n`]*)\n?([\s\S]*?)```/g, (_, lang, code) => {
      const i = fences.length;
      fences.push({ lang: (lang || "").trim(), code: code.replace(/\n$/, "") });
      return `\n\n%%FENCE${i}%%\n\n`;
    });

    const blocks = text.split(/\n{2,}/);
    const html = blocks
      .map((block) => {
        const t = block.trim();
        if (!t) return "";
        const fence = t.match(/^%%FENCE(\d+)%%$/);
        if (fence) {
          const f = fences[Number(fence[1])];
          const lang = escapeHtml(f.lang || "code");
          return `<div class="code-block"><div class="code-head"><span>${lang}</span><button type="button" data-copy-code="${escapeHtml(
            f.code
          ).replace(/"/g, "&quot;")}">Copier</button></div><pre><code>${escapeHtml(
            f.code
          )}</code></pre></div>`;
        }
        if (/^---+$/.test(t) || /^\*\*\*+$/.test(t)) return "<hr>";
        if (t.startsWith("> ")) {
          const body = t
            .split("\n")
            .map((l) => l.replace(/^>\s?/, ""))
            .join("\n");
          return `<blockquote>${inlineMd(body)}</blockquote>`;
        }
        const heading = t.match(/^(#{1,3})\s+(.+)$/);
        if (heading && !t.includes("\n")) {
          const lvl = heading[1].length;
          return `<h${lvl}>${inlineMd(heading[2])}</h${lvl}>`;
        }
        if (/^(\s*[-*+]\s+.+\n?)+$/.test(t + "\n") || /^\s*[-*+]\s+/.test(t)) {
          const items = t
            .split("\n")
            .filter((l) => /^\s*[-*+]\s+/.test(l))
            .map((l) => `<li>${inlineMd(l.replace(/^\s*[-*+]\s+/, ""))}</li>`)
            .join("");
          return `<ul>${items}</ul>`;
        }
        if (/^(\s*\d+\.\s+.+\n?)+$/.test(t + "\n") || /^\s*\d+\.\s+/.test(t)) {
          const items = t
            .split("\n")
            .filter((l) => /^\s*\d+\.\s+/.test(l))
            .map((l) => `<li>${inlineMd(l.replace(/^\s*\d+\.\s+/, ""))}</li>`)
            .join("");
          return `<ol>${items}</ol>`;
        }
        return `<p>${inlineMd(t).replace(/\n/g, "<br>")}</p>`;
      })
      .join("");

    return `<div class="md">${html}</div>`;
  }

  /* ——— Layout ——— */
  function isEmptyView() {
    const conv = currentConv();
    return !conv || conv.messages.length === 0;
  }

  function syncLayout() {
    const empty = isEmptyView();
    els.body.classList.toggle("empty", empty);
    els.emptyState.classList.toggle("hidden", !empty);
    els.messages.classList.toggle("visible", !empty);
    els.dock.classList.toggle("visible", !empty);
    if (empty) els.emptyComposer.appendChild(els.composer);
    else els.dockComposer.appendChild(els.composer);
    autoResize();
  }

  function autoResize() {
    const ta = els.prompt;
    ta.style.height = "auto";
    ta.style.height = Math.min(ta.scrollHeight, 200) + "px";
  }

  function closeSidebar() {
    els.sidebar.classList.remove("open");
    els.backdrop.classList.remove("visible");
  }

  /* ——— Conversations ——— */
  function newChat() {
    const conv = {
      id: uid(),
      title: "Nouveau chat",
      createdAt: Date.now(),
      updatedAt: Date.now(),
      messages: [],
    };
    state.conversations.unshift(conv);
    state.currentId = conv.id;
    saveState();
    renderSidebar();
    renderMessages();
    syncLayout();
    els.prompt.focus();
    closeSidebar();
  }

  function selectConv(id) {
    state.currentId = id;
    saveState();
    renderSidebar();
    renderMessages();
    syncLayout();
    closeSidebar();
  }

  function deleteConv(id, ev) {
    if (ev) ev.stopPropagation();
    state.conversations = state.conversations.filter((c) => c.id !== id);
    if (state.currentId === id) {
      state.currentId = state.conversations[0] ? state.conversations[0].id : null;
    }
    saveState();
    renderSidebar();
    renderMessages();
    syncLayout();
  }

  function startRename(id, ev) {
    if (ev) ev.stopPropagation();
    const titleBtn = els.convList.querySelector(`[data-conv-id="${id}"] .conv-title`);
    if (!titleBtn) return;
    const conv = state.conversations.find((c) => c.id === id);
    const input = document.createElement("input");
    input.type = "text";
    input.className = "conv-title editing";
    input.value = conv.title;
    titleBtn.replaceWith(input);
    input.focus();
    input.select();
    const commit = () => {
      const name = input.value.trim() || conv.title;
      conv.title = name;
      conv.updatedAt = Date.now();
      saveState();
      renderSidebar();
    };
    input.addEventListener("blur", commit);
    input.addEventListener("keydown", (e) => {
      if (e.key === "Enter") {
        e.preventDefault();
        input.blur();
      }
      if (e.key === "Escape") {
        input.value = conv.title;
        input.blur();
      }
    });
  }

  function titleFrom(text) {
    const t = text.replace(/\s+/g, " ").trim();
    return t.length > 42 ? t.slice(0, 42).trim() + "…" : t || "Nouveau chat";
  }

  function renderSidebar() {
    if (!state.conversations.length) {
      els.convList.innerHTML = '<p class="conv-empty">Aucune conversation pour le moment.</p>';
      return;
    }
    els.convList.innerHTML = state.conversations
      .map(
        (c) => `<div class="conv-item${c.id === state.currentId ? " active" : ""}" data-conv-id="${c.id}">
        <button type="button" class="conv-title" data-action="select">${escapeHtml(c.title)}</button>
        <div class="conv-actions">
          <button type="button" class="icon-btn" data-action="rename" title="Renommer">${ICONS.pencil}</button>
          <button type="button" class="icon-btn danger" data-action="delete" title="Supprimer">${ICONS.trash}</button>
        </div>
      </div>`
      )
      .join("");
  }

  function renderMessages() {
    const conv = currentConv();
    els.messages.innerHTML = "";
    if (!conv) return;
    conv.messages.forEach((m, i) => {
      els.messages.appendChild(buildMessage(m, i, false));
    });
    els.messages.scrollTop = els.messages.scrollHeight;
  }

  function buildMessage(msg, index, isStreaming) {
    const wrap = document.createElement("div");
    wrap.className = "msg-wrap";
    wrap.dataset.index = String(index);
    const isUser = msg.role === "user";
    const isError = msg.role === "error";
    const who = isUser ? "user" : "assistant";
    const label = isUser ? "Toi" : isError ? "Erreur" : "Assistant";
    wrap.innerHTML = `<div class="msg ${who}${isError ? " error" : ""}">
      <div class="avatar ${who}">${isUser ? ICONS.user : ICONS.assistant}</div>
      <div class="msg-body">
        <div class="msg-role">${label}</div>
        <div class="content"></div>
        <div class="msg-meta"></div>
      </div>
    </div>`;
    const content = wrap.querySelector(".content");
    if (isUser) {
      const bubble = document.createElement("div");
      bubble.className = "bubble";
      bubble.textContent = msg.content;
      content.appendChild(bubble);
    } else if (isError) {
      const bubble = document.createElement("div");
      bubble.className = "bubble";
      bubble.textContent = msg.content;
      content.appendChild(bubble);
    } else {
      content.innerHTML = renderMarkdown(msg.content || "");
      if (isStreaming) {
        const cur = document.createElement("span");
        cur.className = "cursor";
        content.querySelector(".md")?.appendChild(cur);
      }
    }
    const meta = wrap.querySelector(".msg-meta");
    if (!isUser && !isError && !isStreaming) {
      if (msg.tps) {
        const stat = document.createElement("span");
        stat.className = "stat";
        stat.textContent = `${msg.tps} tokens/s`;
        meta.appendChild(stat);
      }
      const copyBtn = document.createElement("button");
      copyBtn.type = "button";
      copyBtn.className = "icon-btn";
      copyBtn.title = "Copier";
      copyBtn.innerHTML = ICONS.copy;
      copyBtn.addEventListener("click", () => copyText(msg.content, copyBtn));
      meta.appendChild(copyBtn);
      const lastAssistant =
        currentConv() &&
        index === currentConv().messages.length - 1 &&
        msg.role === "assistant";
      if (lastAssistant) {
        const regenBtn = document.createElement("button");
        regenBtn.type = "button";
        regenBtn.className = "icon-btn";
        regenBtn.title = "Régénérer";
        regenBtn.innerHTML = ICONS.regen;
        regenBtn.addEventListener("click", () => regenerate());
        meta.appendChild(regenBtn);
      }
    }
    return wrap;
  }

  function updateStreamingMessage(wrap, text) {
    const content = wrap.querySelector(".content");
    content.innerHTML = renderMarkdown(text);
    const cur = document.createElement("span");
    cur.className = "cursor";
    content.querySelector(".md")?.appendChild(cur);
    els.messages.scrollTop = els.messages.scrollHeight;
  }

  async function copyText(text, btn) {
    try {
      await navigator.clipboard.writeText(text);
      if (btn) {
        const old = btn.innerHTML;
        btn.textContent = "OK";
        setTimeout(() => {
          btn.innerHTML = old;
        }, 1200);
      }
    } catch {
      /* ignore */
    }
  }

  /* ——— Models / API ——— */
  async function loadModels() {
    setStatus("", "Connexion…");
    try {
      const res = await fetch(api("/api/tags"));
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();
      const models = (data.models || []).map((m) => m.name || m.model).filter(Boolean);
      els.modelSelect.innerHTML = "";
      if (!models.length) {
        const opt = document.createElement("option");
        opt.value = state.settings.model;
        opt.textContent = state.settings.model + " (introuvable)";
        els.modelSelect.appendChild(opt);
        setStatus("err", "Aucun modèle");
        return;
      }
      models.forEach((name) => {
        const opt = document.createElement("option");
        opt.value = name;
        opt.textContent = name;
        els.modelSelect.appendChild(opt);
      });
      if (models.includes(state.settings.model)) {
        els.modelSelect.value = state.settings.model;
      } else {
        state.settings.model = models[0];
        els.modelSelect.value = models[0];
        saveState();
      }
      setStatus("ok", "Ollama prêt");
    } catch {
      els.modelSelect.innerHTML = "";
      const opt = document.createElement("option");
      opt.value = state.settings.model || "qwen2.5:7b";
      opt.textContent = opt.value;
      els.modelSelect.appendChild(opt);
      setStatus("err", "Ollama injoignable");
    }
  }

  function setStreaming(on) {
    streaming = on;
    els.body.classList.toggle("streaming", on);
    els.btnSend.disabled = on || !els.prompt.value.trim();
  }

  async function send(text, opts) {
    const regenerate = !!(opts && opts.regenerate);
    const content = (text || "").trim();
    if (!content && !regenerate) return;
    if (streaming) return;

    let conv = currentConv();
    if (!conv) {
      newChat();
      conv = currentConv();
    }

    if (!regenerate) {
      conv.messages.push({ role: "user", content });
      if (conv.title === "Nouveau chat") conv.title = titleFrom(content);
      conv.updatedAt = Date.now();
      // Move to top
      state.conversations = [conv, ...state.conversations.filter((c) => c.id !== conv.id)];
      saveState();
      els.prompt.value = "";
      autoResize();
      renderSidebar();
      renderMessages();
      syncLayout();
    }

    const model = els.modelSelect.value || state.settings.model;
    const messages = [];
    const sys = (state.settings.systemPrompt || "").trim();
    if (sys) messages.push({ role: "system", content: sys });
    conv.messages
      .filter((m) => m.role === "user" || m.role === "assistant")
      .forEach((m) => messages.push({ role: m.role, content: m.content }));

    const assistantMsg = { role: "assistant", content: "" };
    conv.messages.push(assistantMsg);
    const wrap = buildMessage(assistantMsg, conv.messages.length - 1, true);
    els.messages.appendChild(wrap);
    els.messages.scrollTop = els.messages.scrollHeight;

    abortCtl = new AbortController();
    setStreaming(true);

    let tps = null;
    try {
      const res = await fetch(api("/api/chat"), {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          model,
          messages,
          stream: true,
          options: { temperature: Number(state.settings.temperature) || 0 },
        }),
        signal: abortCtl.signal,
      });
      if (!res.ok) {
        const errText = await res.text().catch(() => "");
        throw new Error(errText || `Ollama a répondu HTTP ${res.status}`);
      }
      if (!res.body) throw new Error("Réponse vide d’Ollama.");

      const reader = res.body.getReader();
      const dec = new TextDecoder();
      let buf = "";
      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        buf += dec.decode(value, { stream: true });
        const lines = buf.split("\n");
        buf = lines.pop() || "";
        for (const line of lines) {
          const trimmed = line.trim();
          if (!trimmed) continue;
          let obj;
          try {
            obj = JSON.parse(trimmed);
          } catch {
            continue;
          }
          if (obj.error) throw new Error(obj.error);
          if (obj.message && obj.message.content) {
            assistantMsg.content += obj.message.content;
            updateStreamingMessage(wrap, assistantMsg.content);
          }
          if (obj.done) {
            const ev = Number(obj.eval_count) || 0;
            const ed = Number(obj.eval_duration) || 0;
            if (ev && ed) tps = (ev / (ed / 1e9)).toFixed(1);
          }
        }
      }
      if (buf.trim()) {
        try {
          const obj = JSON.parse(buf.trim());
          if (obj.message && obj.message.content) {
            assistantMsg.content += obj.message.content;
          }
          if (obj.done) {
            const ev = Number(obj.eval_count) || 0;
            const ed = Number(obj.eval_duration) || 0;
            if (ev && ed) tps = (ev / (ed / 1e9)).toFixed(1);
          }
        } catch {
          /* ignore trailing junk */
        }
      }
      if (tps) assistantMsg.tps = tps;
      if (!assistantMsg.content) assistantMsg.content = "…";
    } catch (err) {
      if (err && err.name === "AbortError") {
        if (!assistantMsg.content) assistantMsg.content = "(arrêté)";
      } else {
        conv.messages.pop();
        const errMsg = {
          role: "error",
          content:
            "Impossible de joindre Ollama. Vérifie qu’Ollama tourne, puis que tu as lancé l’app (ou python3 server.py).",
        };
        if (err && err.message && !/Failed to fetch|NetworkError|Load failed/i.test(err.message)) {
          errMsg.content = err.message;
        }
        conv.messages.push(errMsg);
      }
    } finally {
      abortCtl = null;
      setStreaming(false);
      conv.updatedAt = Date.now();
      saveState();
      renderSidebar();
      renderMessages();
      syncLayout();
      els.prompt.focus();
    }
  }

  function stop() {
    if (abortCtl) abortCtl.abort();
  }

  function regenerate() {
    if (streaming) return;
    const conv = currentConv();
    if (!conv) return;
    // Drop trailing error / assistant, keep last user
    while (conv.messages.length && conv.messages[conv.messages.length - 1].role !== "user") {
      conv.messages.pop();
    }
    if (!conv.messages.length) return;
    saveState();
    renderMessages();
    syncLayout();
    send("", { regenerate: true });
  }

  /* ——— Settings ——— */
  function openSettings() {
    els.setUrl.value = state.settings.ollamaUrl || "";
    els.setSystem.value = state.settings.systemPrompt || "";
    els.setTemp.value = String(state.settings.temperature ?? 0.7);
    els.tempVal.textContent = Number(els.setTemp.value).toFixed(1);
    els.overlay.classList.add("open");
    closeSidebar();
  }

  function closeSettings() {
    els.overlay.classList.remove("open");
  }

  function saveSettings() {
    state.settings.ollamaUrl = els.setUrl.value.trim();
    state.settings.systemPrompt = els.setSystem.value;
    state.settings.temperature = Number(els.setTemp.value);
    saveState();
    closeSettings();
    loadModels();
  }

  /* ——— Events ——— */
  els.btnNew.addEventListener("click", newChat);
  els.btnMenu.addEventListener("click", () => {
    els.sidebar.classList.add("open");
    els.backdrop.classList.add("visible");
  });
  els.backdrop.addEventListener("click", closeSidebar);
  els.btnSettings.addEventListener("click", openSettings);
  els.btnSettingsCancel.addEventListener("click", closeSettings);
  els.btnSettingsSave.addEventListener("click", saveSettings);
  els.overlay.addEventListener("click", (e) => {
    if (e.target === els.overlay) closeSettings();
  });
  els.setTemp.addEventListener("input", () => {
    els.tempVal.textContent = Number(els.setTemp.value).toFixed(1);
  });
  els.modelSelect.addEventListener("change", () => {
    state.settings.model = els.modelSelect.value;
    saveState();
  });

  els.convList.addEventListener("click", (e) => {
    const item = e.target.closest(".conv-item");
    if (!item) return;
    const id = item.dataset.convId;
    const action = e.target.closest("[data-action]")?.dataset.action;
    if (action === "delete") deleteConv(id, e);
    else if (action === "rename") startRename(id, e);
    else selectConv(id);
  });

  els.messages.addEventListener("click", (e) => {
    const btn = e.target.closest("[data-copy-code]");
    if (!btn) return;
    const raw = btn.getAttribute("data-copy-code") || "";
    const tmp = document.createElement("textarea");
    tmp.innerHTML = raw;
    copyText(tmp.value, btn);
  });

  els.composer.addEventListener("submit", (e) => {
    e.preventDefault();
    send(els.prompt.value);
  });
  els.btnStop.addEventListener("click", stop);
  els.prompt.addEventListener("input", () => {
    autoResize();
    els.btnSend.disabled = streaming || !els.prompt.value.trim();
  });
  els.prompt.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      if (!streaming) send(els.prompt.value);
    }
  });

  document.addEventListener("keydown", (e) => {
    if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "n" && !e.shiftKey) {
      const tag = (e.target && e.target.tagName) || "";
      if (tag === "INPUT" || tag === "TEXTAREA") return;
      e.preventDefault();
      newChat();
    }
    if (e.key === "Escape") {
      if (els.overlay.classList.contains("open")) closeSettings();
      else if (streaming) stop();
      else closeSidebar();
    }
  });

  /* ——— Init ——— */
  renderSidebar();
  renderMessages();
  syncLayout();
  els.btnSend.disabled = !els.prompt.value.trim();
  loadModels();
  els.prompt.focus();
})();

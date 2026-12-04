(function () {
  "use strict";

  const cfg = window.APP_CONFIG || {};
  const $ = (sel, root) => (root || document).querySelector(sel);
  const $$ = (sel, root) => Array.from((root || document).querySelectorAll(sel));

  const state = { docs: [], timeline: [], entities: null, busy: false };

  function esc(value) {
    return String(value == null ? "" : value).replace(/[&<>"']/g, (ch) => ({
      "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
    }[ch]));
  }

  async function api(path, options) {
    const resp = await fetch(path, options);
    let data = null;
    try { data = await resp.json(); } catch (e) { data = null; }
    if (!resp.ok) {
      const msg = (data && data.error) || ("请求失败（HTTP " + resp.status + "）");
      throw new Error(msg);
    }
    return data || {};
  }

  function setMode() {
    const badge = $("#modeBadge");
    if (!badge) return;
    if (cfg.llmEnabled) {
      badge.textContent = "LLM 生成模式";
      badge.title = "已配置 DeepSeek API Key，问答会调用大模型生成";
    } else {
      badge.textContent = "离线抽取模式";
      badge.title = "未配置 API Key，使用检索 + 抽取式回答";
    }
  }

  async function loadDocs() {
    const data = await api("/api/documents");
    state.docs = data.documents || [];
    renderDocs();
  }

  function renderDocs() {
    const list = $("#docList");
    if (!list) return;
    if (!state.docs.length) {
      list.innerHTML = '<p class="empty">还没有文献，请在 data/docs 下放入 .md 或 .txt 文件。</p>';
      return;
    }
    list.innerHTML = state.docs.map((doc) => {
      const range = doc.year_from && doc.year_to
        ? (doc.year_from === doc.year_to ? doc.year_from + " 年" : doc.year_from + "–" + doc.year_to)
        : "未标注年份";
      return (
        '<button type="button" class="doc-card" data-doc-id="' + esc(doc.id) + '">' +
          "<h3>" + esc(doc.title) + "</h3>" +
          '<div class="doc-meta">' +
            "<span>" + esc(range) + "</span>" +
            "<span>" + doc.chunks + " 段</span>" +
            "<span>" + doc.chars + " 字</span>" +
          "</div>" +
          "<p>" + esc(doc.summary) + "</p>" +
        "</button>"
      );
    }).join("");
  }

  function findDoc(id) {
    return state.docs.find((d) => d.id === id);
  }

  function openDoc(doc) {
    if (!doc) return;
    $("#modalTitle").textContent = doc.title;
    $("#modalBody").textContent = doc.text || doc.summary || "";
    $("#docModal").classList.remove("hidden");
    document.body.style.overflow = "hidden";
  }

  function closeDoc() {
    $("#docModal").classList.add("hidden");
    document.body.style.overflow = "";
  }

  async function loadTimeline() {
    const data = await api("/api/timeline");
    state.timeline = data.events || [];
    renderTimeline();
  }

  function renderTimeline() {
    const box = $("#timeline");
    if (!box) return;
    if (!state.timeline.length) {
      box.innerHTML = '<p class="empty">还没有抽取到带年份的事件。</p>';
      return;
    }
    box.innerHTML = state.timeline.map((item) => (
      '<div class="timeline-item">' +
        '<div class="timeline-year">' + item.year + "</div>" +
        '<div class="timeline-event" data-doc-title="' + esc(item.doc) + '">' +
          esc(item.event) +
        "</div>" +
      "</div>"
    )).join("");
  }

  async function loadEntities() {
    state.entities = await api("/api/entities");
    renderEntities();
  }

  function renderEntities() {
    const box = $("#entities");
    if (!box || !state.entities) return;
    const groups = [
      ["机构", state.entities.organizations || []],
      ["地点", state.entities.places || []],
      ["文献 / 作品", state.entities.quotes || []]
    ];
    const html = groups.map(([label, items]) => {
      if (!items.length) return "";
      return (
        '<div class="entity-group"><h4>' + label + "</h4><div class=\"chips\">" +
        items.map((it) => '<span class="chip">' + esc(it.name) + "<b>" + it.count + "</b></span>").join("") +
        "</div></div>"
      );
    }).join("");
    box.innerHTML = html || '<p class="empty">没有抽取到实体。</p>';
  }

  function scrollMessages() {
    const box = $("#messages");
    if (box) box.scrollTop = box.scrollHeight;
  }

  function appendMessage(role, text, options) {
    const box = $("#messages");
    if (!box) return;
    const wrap = document.createElement("div");
    wrap.className = "message " + role;
    const bubble = document.createElement("div");
    bubble.className = "bubble";
    if (options && options.html) {
      bubble.innerHTML = text;
    } else {
      bubble.textContent = text;
    }
    wrap.appendChild(bubble);
    box.appendChild(wrap);
    scrollMessages();
    return wrap;
  }

  function appendTyping() {
    const wrap = appendMessage(
      "assistant",
      '<span class="typing"><i></i><i></i><i></i></span>',
      { html: true }
    );
    return wrap;
  }

  function formatAnswer(text) {
    const safe = esc(text).replace(/\n/g, "<br>");
    return safe.replace(/\[(\d+)\]/g, '<span class="cite">[$1]</span>');
  }

  function renderCitations(citations) {
    const box = $("#citations");
    if (!box) return;
    if (!citations || !citations.length) {
      box.innerHTML = '<p class="empty">这次回答没有匹配到引用来源。</p>';
      return;
    }
    box.innerHTML = citations.map((c) => (
      '<div class="citation-card" data-doc-id="' + esc(c.doc_id) + '">' +
        "<h4><span>" + esc(c.title) + "</span><span>匹配度 " + c.score + "</span></h4>" +
        "<p>" + esc(c.snippet) + "</p>" +
      "</div>"
    )).join("");
  }

  function switchTab(name) {
    $$(".tab").forEach((btn) => btn.classList.toggle("active", btn.dataset.tab === name));
    $$(".tab-body").forEach((body) => body.classList.toggle("active", body.id === "tab-" + name));
  }

  async function ask(text) {
    const question = (text || "").trim();
    if (!question || state.busy) return;
    state.busy = true;
    $("#sendBtn").disabled = true;
    appendMessage("user", question);
    const typing = appendTyping();
    try {
      const data = await api("/api/ask", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question: question })
      });
      if (typing) typing.remove();
      appendMessage("assistant", formatAnswer(data.answer || ""), { html: true });
      renderCitations(data.citations || []);
      if (data.mode === "llm") {
        $("#answerMode").textContent = "LLM 生成 · 带引用";
      } else {
        $("#answerMode").textContent = "离线抽取 · 带引用";
      }
      if (data.citations && data.citations.length) switchTab("citations");
    } catch (err) {
      if (typing) typing.remove();
      appendMessage("assistant", "请求失败：" + err.message);
    } finally {
      state.busy = false;
      $("#sendBtn").disabled = false;
      $("#question").focus();
    }
  }

  function bind() {
    const form = $("#askForm");
    const input = $("#question");

    form.addEventListener("submit", function (e) {
      e.preventDefault();
      const text = input.value.trim();
      input.value = "";
      input.style.height = "auto";
      ask(text);
    });

    input.addEventListener("keydown", function (e) {
      if (e.key === "Enter" && !e.shiftKey) {
        e.preventDefault();
        form.requestSubmit();
      }
    });

    input.addEventListener("input", function () {
      input.style.height = "auto";
      input.style.height = Math.min(input.scrollHeight, 120) + "px";
    });

    $("#suggestions").addEventListener("click", function (e) {
      const btn = e.target.closest("button");
      if (btn) ask(btn.textContent);
    });

    $("#docList").addEventListener("click", function (e) {
      const card = e.target.closest(".doc-card");
      if (card) openDoc(findDoc(card.dataset.docId));
    });

    $("#timeline").addEventListener("click", function (e) {
      const item = e.target.closest(".timeline-event");
      if (!item) return;
      const doc = state.docs.find((d) => d.title === item.dataset.docTitle);
      if (doc) openDoc(doc);
    });

    $("#citations").addEventListener("click", function (e) {
      const card = e.target.closest(".citation-card");
      if (card) openDoc(findDoc(card.dataset.docId));
    });

    $$(".tab").forEach((btn) => {
      btn.addEventListener("click", () => switchTab(btn.dataset.tab));
    });

    $("#modalClose").addEventListener("click", closeDoc);
    $("#docModal").addEventListener("click", function (e) {
      if (e.target === $("#docModal")) closeDoc();
    });
    document.addEventListener("keydown", function (e) {
      if (e.key === "Escape") closeDoc();
    });
  }

  async function init() {
    setMode();
    bind();
    try {
      await Promise.all([loadDocs(), loadTimeline(), loadEntities()]);
    } catch (err) {
      $("#docList").innerHTML = '<p class="empty">加载失败：' + esc(err.message) + "</p>";
    }
  }

  init();
})();

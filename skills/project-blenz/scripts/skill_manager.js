window.skillManagerView = function skillManagerView(body) {
  if (!document.getElementById("skill-manager-style")) {
    const style = el("style", null, `
      .sk-wrap { display:flex; flex-direction:column; gap:20px; }
      .sk-grid { display:grid; grid-template-columns:repeat(auto-fit, minmax(220px, 1fr)); gap:14px; }
      .sk-card { background:var(--deck); border:1px solid var(--rule); border-radius:14px; padding:16px 18px; }
      .sk-card-head { display:flex; align-items:baseline; justify-content:space-between; gap:10px; }
      .sk-card h3 { margin:0; font:700 16px var(--display); }
      .sk-num { font:800 24px/1 var(--display); color:var(--paper); font-variant-numeric:tabular-nums; }
      .sk-path { color:var(--mist); font-size:12px; margin-top:6px; word-break:break-all; }
      .sk-meta { display:flex; flex-wrap:wrap; gap:8px 16px; margin-top:8px; color:var(--mist); font-size:13px; }
      .sk-meta strong { color:var(--paper); }
      .sk-controls { display:flex; flex-wrap:wrap; align-items:center; gap:12px; }
      .sk-controls input[type=search] { max-width:300px; }
      .sk-list { display:flex; flex-direction:column; border-top:1px solid var(--rule); }
      .sk-row { display:grid; grid-template-columns:minmax(0, 1fr) auto; gap:10px 18px; align-items:start;
        padding:16px 0; border-bottom:1px solid var(--rule); overflow-wrap:anywhere; }
      .sk-title { display:flex; align-items:center; flex-wrap:wrap; gap:8px; font:700 16px var(--display); }
      .sk-desc { color:var(--mist); font-size:14px; margin:5px 0 0; max-width:78ch; }
      .sk-pills { display:flex; flex-wrap:wrap; gap:6px; justify-content:flex-end; align-items:center; }
      .sk-pill { display:inline-block; font-size:12px; font-weight:700; padding:3px 10px; border-radius:20px;
        border:1px solid var(--rule); color:var(--mist); background:var(--tile); white-space:nowrap; }
      .sk-pill.agent { color:var(--paper); }
      .sk-pill.st-up-to-date { color:var(--mint); border-color:rgba(116,211,189,.35); background:rgba(116,211,189,.1); }
      .sk-pill.st-update-available { color:var(--marigold); border-color:rgba(255,201,74,.4); background:var(--marigold-deep); }
      .sk-pill.st-not-installed { color:var(--mist); background:transparent; }
      .sk-pill.st-custom { color:#98bdf7; border-color:rgba(152,189,247,.35); background:rgba(152,189,247,.1); }
      .sk-pill.scripts { font-weight:400; font-size:11px; padding:1px 8px; }
      .sk-hint { background:var(--deck); border:1px solid var(--rule); border-radius:14px; padding:14px 18px; }
      .sk-hint p { margin:0 0 10px; color:var(--mist); font-size:14px; }
      .sk-cmd-row { display:flex; align-items:center; gap:10px; flex-wrap:wrap; }
      .sk-cmd { flex:1; min-width:200px; background:var(--ink); border:1px solid var(--rule); border-radius:10px;
        padding:8px 12px; font:13px/1.4 ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; color:var(--paper);
        overflow:auto; white-space:nowrap; }
      .sk-copy { background:var(--tile); border:1px solid var(--rule); border-radius:10px; padding:7px 14px;
        cursor:pointer; font-weight:700; font-size:13px; color:var(--paper); }
      .sk-copy:hover { background:var(--tile-hi); border-color:var(--mist); }
      @media (max-width:700px) {
        .sk-row { grid-template-columns:1fr; }
        .sk-pills { justify-content:flex-start; }
      }
    `);
    style.id = "skill-manager-style";
    document.head.append(style);
  }

  const STATUS_META = {
    "up-to-date": { label: "Installed", cls: "st-up-to-date" },
    "update-available": { label: "Update available", cls: "st-update-available" },
    "not-installed": { label: "Available", cls: "st-not-installed" },
    "custom": { label: "Custom", cls: "st-custom" },
  };
  const REMOTE_LABEL = {
    "local": "Local only",
    "lan": "LAN",
    "tailscale": "Tailscale",
    "lan+tailscale": "LAN + Tailscale",
  };

  const board = el("section", "board scroll sk-wrap");
  const notice = el("p", "empty", "Loading skills…");
  notice.setAttribute("role", "status");
  const summaryGrid = el("div", "sk-grid");
  const controls = el("div", "sk-controls");
  const search = el("input");
  search.type = "search";
  search.placeholder = "Filter skills…";
  const chips = el("div", "chips");
  controls.append(search, chips);
  const list = el("div", "sk-list");

  const isWin = /Win/i.test(navigator.platform || navigator.userAgent || "");
  const cliText = isWin ? "install.cmd" : "sh install.sh";
  const hint = el("div", "sk-hint");
  hint.append(el("p", null, "Install or update bundled Blenz skills from the release folder, then restart your agent:"));
  const cmdRow = el("div", "sk-cmd-row");
  const code = el("code", "sk-cmd", cliText);
  const copyBtn = el("button", "sk-copy", "Copy");
  copyBtn.type = "button";
  copyBtn.onclick = async () => {
    try {
      await navigator.clipboard.writeText(cliText);
    } catch (_) {
      const ta = el("textarea");
      ta.value = cliText;
      document.body.append(ta);
      ta.select();
      document.execCommand("copy");
      ta.remove();
    }
    copyBtn.textContent = "Copied";
    setTimeout(() => { copyBtn.textContent = "Copy"; }, 1600);
  };
  cmdRow.append(code, copyBtn);
  hint.append(cmdRow);

  board.append(notice, summaryGrid, controls, list, hint);
  body.append(board);

  let data = null;
  let filter = "all";
  let query = "";

  function renderSummary() {
    summaryGrid.replaceChildren();
    for (const t of data.targets || []) {
      const card = el("div", "sk-card");
      const head = el("div", "sk-card-head");
      head.append(el("h3", null, t.label), el("span", "sk-num", String(t.count)));
      const path = el("div", "sk-path", t.path + (t.exists ? "" : " (not created)"));
      card.append(head, path);
      summaryGrid.append(card);
    }
    const cfg = data.config || {};
    const cfgCard = el("div", "sk-card");
    const cfgHead = el("div", "sk-card-head");
    cfgHead.append(el("h3", null, "Hub configuration"));
    const meta = el("div", "sk-meta");
    const mode = el("span", null, "Access: ");
    mode.append(el("strong", null, REMOTE_LABEL[cfg.remote_mode] || cfg.remote_mode || "Local only"));
    const auth = el("span", null, "Password: ");
    auth.append(el("strong", null, cfg.auth_enabled ? "Set" : "Not set"));
    meta.append(mode, auth);
    if (cfg.port) {
      const port = el("span", null, "Port: ");
      port.append(el("strong", null, String(cfg.port)));
      meta.append(port);
    }
    cfgCard.append(cfgHead, meta);
    summaryGrid.append(cfgCard);
  }

  function renderChips() {
    chips.replaceChildren();
    const skills = data.skills || [];
    const defs = [
      ["all", "All", skills.length],
      ["up-to-date", "Installed", skills.filter(s => s.status === "up-to-date").length],
      ["update-available", "Update available", skills.filter(s => s.status === "update-available").length],
      ["not-installed", "Available", skills.filter(s => s.status === "not-installed").length],
      ["custom", "Custom", skills.filter(s => s.status === "custom").length],
    ];
    for (const [id, label, count] of defs) {
      if (id !== "all" && !count) continue;
      const b = el("button", "chip" + (filter === id ? " on" : ""), label);
      b.type = "button";
      b.append(el("b", null, String(count)));
      b.onclick = () => { filter = id; renderChips(); renderList(); };
      chips.append(b);
    }
  }

  function renderList() {
    list.replaceChildren();
    const skills = (data.skills || []).filter(s => {
      if (filter !== "all" && s.status !== filter) return false;
      if (!query) return true;
      const hay = (s.name + " " + s.description + " " + (s.agents || []).join(" ")).toLowerCase();
      return hay.includes(query);
    });
    if (!skills.length) {
      list.append(el("p", "empty", (data.skills || []).length ? "No skills match your filter." : "No skills found."));
      return;
    }
    for (const s of skills) {
      const row = el("article", "sk-row");
      const info = el("div");
      const title = el("div", "sk-title", s.name);
      if (s.has_scripts) title.append(el("span", "sk-pill scripts", "scripts"));
      info.append(title);
      if (s.description) info.append(el("p", "sk-desc", s.description));

      const pills = el("div", "sk-pills");
      for (const ag of s.agents || []) {
        const pill = el("span", "sk-pill agent", ag);
        if (s.paths && s.paths[ag]) pill.title = s.paths[ag];
        pills.append(pill);
      }
      const st = STATUS_META[s.status] || { label: s.status, cls: "st-not-installed" };
      pills.append(el("span", "sk-pill " + st.cls, st.label));

      row.append(info, pills);
      list.append(row);
    }
  }

  search.oninput = () => { query = search.value.trim().toLowerCase(); if (data) renderList(); };

  const fetcher = typeof api === "function"
    ? () => api("/api/skills")
    : () => fetch("/api/skills").then(r => { if (!r.ok) throw new Error(r.status); return r.json(); });

  fetcher().then(res => {
    data = res;
    notice.hidden = true;
    renderSummary();
    renderChips();
    renderList();
  }).catch(() => {
    notice.hidden = false;
    notice.textContent = "Could not load skills inventory.";
  });
};

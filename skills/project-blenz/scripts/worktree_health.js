(() => {
  const style = document.createElement("style");
  style.textContent = `
    .wt-health { margin:0 0 18px; display:flex; flex-direction:column; gap:12px; }
    .wt-health-banner { display:flex; align-items:center; justify-content:space-between; flex-wrap:wrap; gap:10px 18px;
      padding:12px 16px; border-radius:12px; background:var(--deck); border:1px solid var(--rule); font-size:14px; color:var(--mist); }
    .wt-health-stats { display:flex; align-items:center; flex-wrap:wrap; gap:8px 16px; }
    .wt-health-stats strong { color:var(--paper); font-family:var(--display); font-weight:700; }
    .wt-health-space { color:var(--marigold); font-family:var(--display); font-weight:700; }
    .wt-health-meta { display:flex; align-items:center; gap:8px; flex-wrap:wrap; margin-top:6px; font-weight:400; font-size:12px; }
    .wt-pill { display:inline-flex; align-items:center; padding:2px 9px; border-radius:20px; font-weight:700; line-height:1.4;
      border:1px solid var(--rule); background:var(--tile); color:var(--mist); }
    .wt-pill.merged { color:var(--mint); border-color:color-mix(in srgb, var(--mint) 40%, var(--rule)); }
    .wt-pill.stale { color:var(--marigold); background:var(--marigold-deep); border-color:color-mix(in srgb, var(--marigold) 40%, var(--rule)); }
    .wt-pill.dirty { color:var(--coral); border-color:color-mix(in srgb, var(--coral) 45%, var(--rule)); }
    .wt-remove { background:transparent; border:1px solid var(--rule); color:var(--mist); border-radius:8px;
      padding:2px 9px; font-size:12px; line-height:1.4; cursor:pointer; }
    .wt-remove:hover { color:var(--coral); border-color:var(--coral); }
    .wt-remove:disabled { opacity:.55; cursor:default; }
    .wt-line[hidden] { display:none; }
  `;
  document.head.append(style);

  function formatSpace(n) {
    if (n == null) return "measuring…";
    if (n >= 1024 ** 3) {
      const gb = n / (1024 ** 3);
      return gb.toFixed(gb < 10 ? 1 : 0) + " GB";
    }
    if (n >= 1024 ** 2) {
      const mb = n / (1024 ** 2);
      return mb.toFixed(mb < 10 ? 1 : 0) + " MB";
    }
    if (n >= 1024) return Math.round(n / 1024) + " KB";
    return n + " B";
  }

  function matchesFilter(status, reclaimable, filter) {
    if (!filter || filter === "all") return true;
    if (filter === "reclaimable") return Boolean(reclaimable);
    return status === filter;
  }

  function applyFilter(board, filter) {
    for (const row of board.querySelectorAll(".wt-line:not(.wt-labels)")) {
      const status = row.dataset.healthStatus || "active";
      const reclaimable = row.dataset.reclaimable === "1";
      row.hidden = !matchesFilter(status, reclaimable, filter);
    }
  }

  function summarize(wts) {
    const counts = { total: wts.length, merged: 0, stale: 0, dirty: 0, reclaimable: 0, bytes: 0, measuring: false };
    for (const w of wts) {
      const h = w && !w.main ? w.health : null;
      if (!h) continue;
      if (h.status === "merged") counts.merged++;
      else if (h.status === "stale") counts.stale++;
      else if (h.status === "dirty") counts.dirty++;
      if (h.reclaimable) {
        counts.reclaimable++;
        if (w.size == null) counts.measuring = true;
        else counts.bytes += w.size;
      }
    }
    return counts;
  }

  window.addWorktreeHealth = function addWorktreeHealth(board, ctx) {
    if (!board || !ctx) return;
    const wts = Array.isArray(ctx.wts) ? ctx.wts : [];
    const s = summarize(wts);
    if (!ctx.healthFilter) ctx.healthFilter = "all";

    let panel = board.querySelector(".wt-health");
    if (!panel) {
      panel = el("div", "wt-health");
      board.prepend(panel);
    }

    const banner = el("div", "wt-health-banner");
    const stats = el("div", "wt-health-stats");
    const mergedItem = el("span", null, "Merged ");
    mergedItem.prepend(el("strong", null, String(s.merged)), " ");
    const staleItem = el("span", null, "Stale ");
    staleItem.prepend(el("strong", null, String(s.stale)), " ");
    stats.append(mergedItem, staleItem);

    const spaceText = s.reclaimable === 0
      ? "0 MB reclaimable"
      : (s.measuring && s.bytes === 0 ? "Measuring reclaimable…" : formatSpace(s.bytes) + " reclaimable");
    const space = el("span", "wt-health-space", spaceText);
    banner.append(stats, space);

    const chips = el("div", "chips");
    const filters = [
      ["all", "All", s.total],
      ["reclaimable", "Reclaimable", s.reclaimable],
      ["merged", "Merged", s.merged],
      ["stale", "Stale", s.stale],
      ["dirty", "Dirty", s.dirty],
    ];
    for (const [key, label, count] of filters) {
      const btn = el("button", "chip" + (ctx.healthFilter === key ? " on" : ""), label);
      btn.type = "button";
      btn.append(el("b", null, String(count)));
      btn.onclick = () => {
        ctx.healthFilter = key;
        for (const c of chips.children) c.classList.remove("on");
        btn.classList.add("on");
        applyFilter(board, key);
        if (typeof ctx.onHealthFilter === "function") ctx.onHealthFilter(key);
      };
      chips.append(btn);
    }

    panel.replaceChildren(banner, chips);
    applyFilter(board, ctx.healthFilter);
  };

  window.decorateWorktree = function decorateWorktree(row, w, ctx) {
    if (!row || !w) return;
    const h = !w.main ? w.health : null;
    const status = h ? h.status : (w.main ? "main" : "active");
    const reclaimable = Boolean(h && h.reclaimable);

    row.dataset.wtId = w.id || "";
    row.dataset.healthStatus = status;
    row.dataset.reclaimable = reclaimable ? "1" : "0";
    row.hidden = !matchesFilter(status, reclaimable, ctx && ctx.healthFilter);

    if (!h || status === "active") return;

    const host = row.firstElementChild || row;
    const existing = host.querySelector(".wt-health-meta");
    if (existing) existing.remove();

    const meta = el("div", "wt-health-meta");
    let label = status;
    if (status === "merged") label = "Merged";
    else if (status === "stale") label = h.age_days != null ? `Stale · ${h.age_days}d` : "Stale";
    else if (status === "dirty") label = "Dirty";

    const pill = el("span", `wt-pill ${status}`, label);
    if (h.reason) pill.title = h.reason;
    meta.append(pill);

    if (reclaimable) {
      const btn = el("button", "wt-remove", "Remove…");
      btn.type = "button";
      btn.onclick = async e => {
        e.stopPropagation();
        const ok = window.confirm(
          `Remove worktree "${w.branch}"?\n\nPath: ${w.path}\n\nThis removes the worktree directory from disk.`
        );
        if (!ok) return;
        btn.disabled = true;
        btn.textContent = "Removing…";
        try {
          await api(`/api/projects/${encodeURIComponent(ctx.pid)}/worktrees/remove`, {
            method: "POST",
            headers: { "Content-Type": "application/json", "X-Blenz": "1" },
            body: JSON.stringify({ wt_id: w.id, confirm: true }),
          });
          if (typeof ctx.loadWts === "function") {
            await ctx.loadWts();
          } else if (typeof ctx.refresh === "function") {
            await ctx.refresh();
          } else {
            const board = row.closest(".worktrees");
            if (Array.isArray(ctx.wts)) ctx.wts = ctx.wts.filter(x => x.id !== w.id);
            row.remove();
            if (board) window.addWorktreeHealth(board, ctx);
          }
        } catch (err) {
          btn.disabled = false;
          btn.textContent = "Remove…";
          window.alert(err && err.message ? err.message : "Could not remove worktree.");
        }
      };
      meta.append(btn);
    }

    host.append(meta);
  };
})();

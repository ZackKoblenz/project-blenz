(() => {
  "use strict";

  const STYLE_ID = "blenz-history-style";
  function injectStyle() {
    if (document.getElementById(STYLE_ID)) return;
    const style = document.createElement("style");
    style.id = STYLE_ID;
    style.textContent = `
      .round-group { border-top:1px solid var(--rule); }
      .round-group:first-child { border-top:0; }
      .round-group + .pitch.done { border-top:1px solid var(--rule); }
      .round-group:not(:has(.pitch:not(.hide))) { display:none; }
      .round-group.collapsed > .rg-timeline { display:none; }

      .rg-head .rg-title-row { display:flex; align-items:center; gap:8px; flex-wrap:wrap; }
      .rg-badge { font:600 12px/1.2 var(--display); color:var(--marigold); background:var(--marigold-deep);
        border:1px solid rgba(255,201,74,.28); border-radius:20px; padding:2px 8px; white-space:nowrap; }
      .rg-verdict { display:block; font-size:14px; margin-top:3px; color:var(--mist); }
      .rg-verdict::before { margin-right:6px; font-weight:700; }
      .rg-verdict.approve::before { content:"\\2713"; color:var(--mint); }
      .rg-verdict.revise { color:var(--coral); }
      .rg-verdict.revise::before { content:"\\21BA"; color:var(--coral); }

      .rg-timeline { position:relative; margin:4px 0 20px 22px; padding-left:22px; }
      .rg-timeline::before { content:""; position:absolute; left:5px; top:12px; bottom:18px; width:2px; background:var(--rule); }

      .rg-step { position:relative; padding-bottom:14px; }
      .rg-step:last-child { padding-bottom:0; }
      .rg-step.hide { display:none; }
      .rg-dot { position:absolute; left:-22px; top:7px; width:12px; height:12px; border-radius:50%;
        background:var(--mint); border:2px solid var(--ink); box-shadow:0 0 0 1px var(--rule); }
      .rg-step.revise .rg-dot { background:var(--coral); }
      .rg-step.latest.approve .rg-dot { background:var(--marigold); }

      .rg-meta { display:flex; align-items:baseline; gap:10px; flex-wrap:wrap; font-size:13px; margin-bottom:6px; }
      .rg-round { font:700 13px var(--display); color:var(--paper); }
      .rg-status { font-weight:700; }
      .rg-status.approve { color:var(--mint); }
      .rg-status.revise { color:var(--coral); }
      .rg-step.latest.approve .rg-status.approve { color:var(--marigold); }
      .rg-date { color:var(--mist); margin-left:auto; }

      .rg-feedback { margin:0 0 8px; padding:6px 10px; border-left:2px solid var(--rule);
        background:var(--deck); border-radius:0 8px 8px 0; color:var(--mist); font-size:13px;
        white-space:pre-wrap; overflow-wrap:anywhere; }
      .rg-step.revise .rg-feedback { border-left-color:var(--coral); }

      .rg-card { background:var(--deck); border:1px solid var(--rule); border-radius:12px; padding:0 12px; }
      .rg-card > .pitch.done { border:0; }
      .rg-card > .pitch.done:not(.collapsed) { padding-bottom:16px; }
      .rg-card > .pitch.done > .mini { padding:10px 2px; }

      @media (max-width: 900px) {
        .rg-timeline { margin-left:10px; padding-left:18px; }
        .rg-dot { left:-18px; }
        .rg-card { padding:0 8px; }
      }
      @media (max-width: 420px) {
        .rg-date { display:none; }
      }
    `;
    document.head.append(style);
  }

  injectStyle();

  const cache = new WeakMap();

  function isRevision(d) {
    if (!d) return false;
    if (d.action === "revise") return true;
    return !d.approved && !(Array.isArray(d.selected) && d.selected.length);
  }

  function approvedLabel(d) {
    if (!d) return "";
    if (Array.isArray(d.selected) && d.selected.length > 1) {
      return d.selected.map(o => o && o.label).filter(Boolean).join(", ");
    }
    if (d.approved && d.approved.label) return d.approved.label;
    if (Array.isArray(d.selected) && d.selected[0] && d.selected[0].label) return d.selected[0].label;
    return "";
  }

  function verdictText(d) {
    if (isRevision(d)) return "Revisions requested";
    const label = approvedLabel(d);
    return label ? "Approved \u00B7 " + label : "Approved";
  }

  function shortDate(iso) {
    if (!iso) return "";
    const dt = new Date(iso);
    return isNaN(dt) ? "" : dt.toLocaleDateString(undefined, { month: "short", day: "numeric" });
  }

  function compareTime(a, b) {
    const ta = (a.p && a.p.created) || (a.decision && a.decision.decided_at) || "";
    const tb = (b.p && b.p.created) || (b.decision && b.decision.decided_at) || "";
    return ta.localeCompare(tb) || String(a.p.id).localeCompare(String(b.p.id));
  }

  function snippet(text, max) {
    const clean = String(text || "").trim();
    if (clean.length <= max) return { text: clean, truncated: false };
    return { text: clean.slice(0, max - 1).trimEnd() + "\u2026", truncated: true };
  }

  function buildThumb(latest) {
    const d = latest.decision;
    if (d && d.approved && d.approved.kind === "image") {
      const img = el("img", "mini-thumb");
      img.src = `/pitchfile/${encodeURIComponent(latest.p.id)}/${encodeURIComponent(d.approved.id)}`;
      img.alt = "";
      return img;
    }
    const icons = { audio: "\u266B", video: "\u25B7", text: "T", model: "\u25C7" };
    const icon = d && d.approved ? (icons[d.approved.kind] || "\u25A7") : "\u21BA";
    return el("span", "mini-thumb", icon);
  }

  function updateGroup(record, chain) {
    const latest = chain[chain.length - 1];
    const d = latest.decision;
    const rev = isRevision(d);
    const groupEl = record.el;

    // Header row
    const head = el("button", "mini rg-head");
    head.type = "button";
    const copy = el("span", "mini-copy");
    const titleRow = el("span", "rg-title-row");
    titleRow.append(
      el("span", "mini-title", latest.p.title),
      el("span", "rg-badge", `${chain.length} rounds`)
    );
    const verdict = el("span", "rg-verdict " + (rev ? "revise" : "approve"), verdictText(d));
    copy.append(titleRow, verdict);

    head.append(buildThumb(latest), copy);
    if (latest.el && latest.el.querySelector(".mini .ptag") && latest.p.project_name) {
      head.append(el("span", "ptag", latest.p.project_name));
    }
    head.append(el("span", "mini-date", shortDate(d && d.decided_at)), el("span", "chev"));
    if (d && d.feedback) head.title = "Latest feedback: " + d.feedback;

    const setOpen = open => {
      record.expanded = open;
      groupEl.classList.toggle("collapsed", !open);
      head.setAttribute("aria-expanded", String(open));
    };
    head.onclick = () => setOpen(groupEl.classList.contains("collapsed"));
    setOpen(record.expanded);

    // Chronological evolution timeline
    const timeline = el("div", "rg-timeline");
    chain.forEach((entry, i) => {
      const ed = entry.decision;
      const isRev = isRevision(ed);
      const isLatest = i === chain.length - 1;
      const step = el("div", "rg-step " + (isRev ? "revise" : "approve") + (isLatest ? " latest" : ""));
      step.append(el("span", "rg-dot"));

      const meta = el("div", "rg-meta");
      meta.append(
        el("span", "rg-round", `Round ${i + 1}`),
        el("span", "rg-status " + (isRev ? "revise" : "approve"), verdictText(ed))
      );
      const dateStr = shortDate(ed && ed.decided_at);
      if (dateStr) meta.append(el("span", "rg-date", dateStr));
      step.append(meta);

      const fb = snippet(ed && ed.feedback, 160);
      if (fb.text) {
        const fbEl = el("p", "rg-feedback", fb.text);
        if (fb.truncated) fbEl.title = ed.feedback.trim();
        step.append(fbEl);
      }

      const cardWrap = el("div", "rg-card");
      cardWrap.append(entry.el);
      step.append(cardWrap);
      timeline.append(step);
    });

    groupEl.replaceChildren(head, timeline);

    const kinds = [...new Set(chain.flatMap(e => e.kinds || []))];
    record.sig = chain.map(e => e.p.id).join("\0");
    record.els = chain.map(e => e.el);
    record.wrapper = {
      el: groupEl,
      kinds,
      p: latest.p,
      decision: latest.decision,
      rounds: chain,
      _isRoundGroup: true,
    };
  }

  function orderChain(members, byId) {
    const memberSet = new Set(members.map(m => m.p.id));
    const children = new Map();
    const roots = [];

    for (const m of members) {
      const pid = m.p.parent_id;
      if (pid && pid !== m.p.id && memberSet.has(pid)) {
        let list = children.get(pid);
        if (!list) { list = []; children.set(pid, list); }
        list.push(m);
      } else {
        roots.push(m);
      }
    }

    for (const list of children.values()) list.sort(compareTime);
    roots.sort(compareTime);

    const ordered = [];
    const visited = new Set();

    function visit(node) {
      if (!node || visited.has(node.p.id)) return;
      visited.add(node.p.id);
      ordered.push(node);
      const kids = children.get(node.p.id);
      if (kids) {
        for (const k of kids) visit(k);
      }
    }

    for (const r of roots) visit(r);

    // Pure cycle fallback: include any unvisited members chronologically.
    if (ordered.length < members.length) {
      const rest = members.filter(m => !visited.has(m.p.id)).sort(compareTime);
      for (const m of rest) visit(m);
    }

    return ordered;
  }

  window.groupRounds = function groupRounds(sorted, all) {
    injectStyle();
    if (!Array.isArray(sorted) || !sorted.length) return sorted || [];

    // Idempotency: unwrap any previously grouped entries so groups never nest.
    const flat = [];
    for (const item of sorted) {
      if (item && item._isRoundGroup && Array.isArray(item.rounds)) {
        for (const r of item.rounds) flat.push(r);
      } else {
        flat.push(item);
      }
    }

    const byId = new Map();
    for (const entry of flat) {
      if (entry && entry.p && entry.p.id) byId.set(entry.p.id, entry);
    }

    // Build undirected adjacency for valid parent_id links within sorted (ignoring self-links).
    const adj = new Map();
    const link = (a, b) => {
      if (!adj.has(a)) adj.set(a, new Set());
      if (!adj.has(b)) adj.set(b, new Set());
      adj.get(a).add(b);
      adj.get(b).add(a);
    };

    for (const entry of flat) {
      const id = entry && entry.p && entry.p.id;
      const pid = entry && entry.p && entry.p.parent_id;
      if (id && pid && pid !== id && byId.has(pid)) {
        link(id, pid);
      }
    }

    // Find connected components (chains) and map each member to its ordered chain.
    const seen = new Set();
    const chainOf = new Map();
    const latestOf = new Map();

    for (const id of adj.keys()) {
      if (seen.has(id)) continue;
      const comp = [];
      const queue = [id];
      seen.add(id);
      while (queue.length) {
        const cur = queue.shift();
        comp.push(byId.get(cur));
        for (const nxt of adj.get(cur)) {
          if (!seen.has(nxt)) {
            seen.add(nxt);
            queue.push(nxt);
          }
        }
      }
      if (comp.length < 2) continue;
      const ordered = orderChain(comp, byId);
      const latest = ordered[ordered.length - 1];
      for (const m of ordered) {
        chainOf.set(m.p.id, ordered);
        latestOf.set(m.p.id, latest);
      }
    }

    if (!chainOf.size) return flat;

    const result = [];
    const emitted = new Set();

    for (const entry of flat) {
      const id = entry && entry.p && entry.p.id;
      const chain = id && chainOf.get(id);
      if (!chain) {
        result.push(entry);
        continue;
      }

      const latest = latestOf.get(id);
      if (entry !== latest || emitted.has(latest.p.id)) continue;
      emitted.add(latest.p.id);

      const root = chain[0];
      let record = cache.get(root.el);
      const sig = chain.map(e => e.p.id).join("\0");
      const sameEls = record && record.sig === sig &&
        record.els.length === chain.length &&
        record.els.every((node, i) => node === chain[i].el);

      if (!sameEls) {
        if (!record) {
          record = { el: el("section", "round-group collapsed"), expanded: false, sig: "", els: [], wrapper: null };
          cache.set(root.el, record);
        }
        updateGroup(record, chain);
      }

      result.push(record.wrapper);
    }

    return result;
  };
})();

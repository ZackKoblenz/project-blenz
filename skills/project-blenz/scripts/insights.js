(() => {
  "use strict";

  const STYLE_ID = "blenz-insights-style";
  const WARN_VAL = /^(warn|warning|fail|failed|error|bad|critical)$/i;
  const OK_VAL = /^(pass|passed|ok|good|clean|valid)$/i;
  const WARN_KEY = /clip|error|fail|missing|leak|overflow|invalid|warn/i;
  const OK_KEY = /loop|valid|clean|seamless|manifold|pass|ok/i;

  function ensureStyle() {
    if (document.getElementById(STYLE_ID)) return;
    const style = document.createElement("style");
    style.id = STYLE_ID;
    style.textContent = `
      .insights-pitch { display:flex; flex-wrap:wrap; gap:6px; margin:12px 0 -4px; }
      .insights-wrap { margin-top:10px; }
      .opt.visual .insights-wrap { margin:0 14px 12px; }
      .insights-strip { display:flex; flex-wrap:wrap; gap:6px; }
      .insight-pill { display:inline-flex; align-items:baseline; gap:5px; padding:2px 8px; border-radius:6px;
        background:var(--ink); border:1px solid var(--rule); font-size:12px; line-height:1.4;
        font-variant-numeric:tabular-nums; color:var(--mist); }
      .insight-pill b { font-weight:700; color:inherit; }
      .insight-pill.ok { color:var(--mint); border-color:rgba(116,211,189,.35); }
      .insight-pill.warn { color:var(--coral); border-color:rgba(255,143,126,.45); }
      .insights-warnings { list-style:none; margin:8px 0 0; padding:0; display:grid; gap:4px; }
      .insights-warnings li { font-size:12px; line-height:1.35; color:var(--coral);
        padding:4px 8px; border-radius:6px; background:rgba(255,143,126,.1); border:1px solid rgba(255,143,126,.3); }
    `;
    document.head.append(style);
  }

  function formatKey(key) {
    return String(key).replace(/[_-]+/g, " ").trim();
  }

  function formatNumber(n) {
    if (!Number.isFinite(n)) return String(n);
    if (Number.isInteger(n)) return Math.abs(n) >= 1000 ? n.toLocaleString() : String(n);
    return String(Math.round(n * 100) / 100);
  }

  function formatVal(v) {
    if (v == null || v === "") return null;
    if (typeof v === "boolean") return v ? "yes" : "no";
    if (typeof v === "number") return formatNumber(v);
    if (typeof v === "string") return v;
    if (Array.isArray(v)) return v.length ? v.map(x => formatVal(x)).filter(Boolean).join(", ") : null;
    if (typeof v === "object") {
      if ("x" in v && "y" in v) {
        const dims = [v.x, v.y, v.z].filter(d => d != null).map(formatVal);
        return dims.join(" × ");
      }
      const parts = Object.entries(v).map(([k, val]) => {
        const f = formatVal(val);
        return f != null ? formatKey(k) + ": " + f : null;
      }).filter(Boolean);
      return parts.length ? parts.join(", ") : null;
    }
    return String(v);
  }

  function toneFor(key, raw, explicitStatus) {
    const st = explicitStatus ?? (key === "status" ? raw : null);
    if (typeof st === "string") {
      if (WARN_VAL.test(st)) return "warn";
      if (OK_VAL.test(st)) return "ok";
    }
    if (typeof raw === "string") {
      if (WARN_VAL.test(raw)) return "warn";
      if (OK_VAL.test(raw)) return "ok";
    }
    if (typeof raw === "boolean") {
      if (WARN_KEY.test(key)) return raw ? "warn" : "ok";
      if (OK_KEY.test(key)) return raw ? "ok" : "warn";
    }
    return "neutral";
  }

  function collectEntries(obj) {
    if (!obj || typeof obj !== "object" || Array.isArray(obj)) return [];
    const items = [];
    for (const [key, raw] of Object.entries(obj)) {
      if (raw == null || raw === "") continue;
      let label = formatKey(key);
      let text, tone;
      if (typeof raw === "object" && !Array.isArray(raw) && "value" in raw) {
        if (raw.label) label = String(raw.label);
        const formatted = formatVal(raw.value);
        if (formatted == null) continue;
        text = raw.unit ? formatted + " " + raw.unit : formatted;
        tone = toneFor(key, raw.value, raw.status);
      } else {
        text = formatVal(raw);
        if (text == null) continue;
        tone = toneFor(key, raw, null);
      }
      items.push({ label, text, tone });
    }
    return items;
  }

  function buildStrip(entries, cls) {
    const strip = el("div", cls || "insights-strip");
    for (const item of entries) {
      const pill = el("span", "insight-pill" + (item.tone !== "neutral" ? " " + item.tone : ""));
      pill.append(item.label + " ", el("b", null, item.text));
      strip.append(pill);
    }
    return strip;
  }

  window.addInsights = function addInsights(card, p) {
    if (!card || !p || card.dataset.insightsInit) return;
    const pitchEntries = [...collectEntries(p.metrics), ...collectEntries(p.insights)];
    const optPayloads = (p.options || []).map(o => ({
      id: String(o.id),
      entries: [...collectEntries(o.metrics), ...collectEntries(o.insights)],
      warnings: Array.isArray(o.warnings) ? o.warnings.filter(w => w != null && String(w).trim() !== "") : [],
    })).filter(x => x.entries.length || x.warnings.length);

    if (!pitchEntries.length && !optPayloads.length) return;
    card.dataset.insightsInit = "1";
    ensureStyle();

    if (pitchEntries.length) {
      const strip = buildStrip(pitchEntries, "insights-pitch");
      const opts = card.querySelector(".opts");
      if (opts) opts.before(strip);
      else card.append(strip);
    }

    if (optPayloads.length) {
      const optEls = [...card.querySelectorAll(".opt")];
      for (const payload of optPayloads) {
        const optEl = optEls.find(x => x.dataset.id === payload.id);
        if (!optEl) continue;
        const wrap = el("div", "insights-wrap");
        if (payload.entries.length) wrap.append(buildStrip(payload.entries));
        if (payload.warnings.length) {
          const ul = el("ul", "insights-warnings");
          for (const w of payload.warnings) ul.append(el("li", null, String(w)));
          wrap.append(ul);
        }
        optEl.append(wrap);
      }
    }
  };
})();

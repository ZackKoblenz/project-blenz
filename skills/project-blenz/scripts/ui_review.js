(() => {
  "use strict";

  const STYLE_ID = "blenz-ui-review-style";
  const SVG_ID = "blenz-ui-review-filters";
  const UI_HINT = /\b(ui|hud|menu|screen|dialog|modal|overlay|layout|inventory|pause|settings|button|widget|interface|mockup)\b/i;

  function ensureAssets() {
    if (!document.getElementById(STYLE_ID)) {
      const style = document.createElement("style");
      style.id = STYLE_ID;
      style.textContent = `
        .pitch-tools { display:flex; flex-wrap:wrap; align-items:center; gap:8px; margin-top:12px; }
        .ui-rev-toggle { background:transparent; border:1px solid var(--rule); color:var(--mist);
          border-radius:9px; padding:6px 12px; min-height:34px; font-size:13px; cursor:pointer; }
        .ui-rev-toggle:hover { color:var(--paper); border-color:var(--mist); }
        .ui-rev-toggle[aria-expanded="true"] { background:var(--tile-hi); color:var(--paper); border-color:var(--marigold); }
        .ui-rev-bar { display:flex; flex-wrap:wrap; align-items:center; gap:8px; margin-top:10px;
          padding:8px 10px; background:var(--ink); border:1px solid var(--rule); border-radius:10px; font-size:13px; }
        .ui-rev-bar[hidden] { display:none; }
        .ui-rev-pill { display:inline-flex; align-items:center; gap:6px; padding:4px 10px; border-radius:20px;
          border:1px solid var(--rule); color:var(--mist); cursor:pointer; user-select:none; }
        .ui-rev-pill:hover { color:var(--paper); border-color:var(--mist); }
        .ui-rev-pill:has(input:checked) { background:var(--tile-hi); color:var(--paper); border-color:var(--marigold); }
        .ui-rev-pill input { accent-color:var(--marigold); margin:0; cursor:pointer; }
        .ui-rev-host { position:relative; }
        .ui-rev-layer { position:absolute; pointer-events:none; z-index:2; overflow:hidden; }
        .ui-rev-guide { position:absolute; box-sizing:border-box; pointer-events:none; }
        .ui-rev-guide span { position:absolute; font:700 10px/1 var(--body); letter-spacing:.02em;
          padding:2px 4px; border-radius:3px; background:rgba(17,20,28,.75); white-space:nowrap; }
        .ui-rev-safe-action { inset:2.5%; border:1px dashed rgba(116,211,189,.75); }
        .ui-rev-safe-action span { top:2px; left:2px; color:var(--mint); }
        .ui-rev-safe-title { inset:5%; border:1px dashed rgba(255,201,74,.82); }
        .ui-rev-safe-title span { top:2px; right:2px; color:var(--marigold); }
        .ui-rev-aspect { border:1px dashed rgba(235,231,220,.55); }
        .ui-rev-aspect[data-aspect="16:9"] { border-color:rgba(116,211,189,.7); }
        .ui-rev-aspect[data-aspect="16:9"] span { bottom:2px; left:2px; color:var(--mint); }
        .ui-rev-aspect[data-aspect="16:10"] { border-color:rgba(255,201,74,.75); }
        .ui-rev-aspect[data-aspect="16:10"] span { bottom:2px; right:2px; color:var(--marigold); }
        .ui-rev-aspect[data-aspect="21:9"] { border-color:rgba(255,143,126,.75); }
        .ui-rev-aspect[data-aspect="21:9"] span { top:2px; left:50%; transform:translateX(-50%); color:var(--coral); }
        .ui-rev-gray img { filter:grayscale(1); }
        .ui-rev-cb img { filter:url(#blenz-deuteranopia); }
        .ui-rev-gray.ui-rev-cb img { filter:url(#blenz-deuteranopia) grayscale(1); }
      `;
      document.head.append(style);
    }
    if (!document.getElementById(SVG_ID)) {
      const ns = "http://www.w3.org/2000/svg";
      const svg = document.createElementNS(ns, "svg");
      svg.id = SVG_ID;
      svg.setAttribute("aria-hidden", "true");
      svg.style.cssText = "position:absolute;width:0;height:0;pointer-events:none;overflow:hidden";
      const filter = document.createElementNS(ns, "filter");
      filter.id = "blenz-deuteranopia";
      const matrix = document.createElementNS(ns, "feColorMatrix");
      matrix.setAttribute("type", "matrix");
      matrix.setAttribute("values", "0.625 0.375 0 0 0  0.7 0.3 0 0 0  0 0.3 0.7 0 0  0 0 0 1 0");
      filter.append(matrix);
      svg.append(filter);
      document.body.append(svg);
    }
  }

  function looksLikeUI(p) {
    if (p.ui_review) return true;
    const parts = [p.title, p.question, ...(Array.isArray(p.tags) ? p.tags : [])];
    for (const o of p.options || []) parts.push(o.label, o.name, o.note);
    return UI_HINT.test(parts.filter(Boolean).join(" "));
  }

  function imageRect(media, img) {
    const cw = media.clientWidth, ch = media.clientHeight;
    if (!cw || !ch) return { x: 0, y: 0, w: 0, h: 0 };
    if (img.naturalWidth && img.naturalHeight) {
      const ir = img.naturalWidth / img.naturalHeight;
      const cr = cw / ch;
      if (ir > cr) {
        const h = cw / ir;
        return { x: 0, y: (ch - h) / 2, w: cw, h };
      }
      const w = ch * ir;
      return { x: (cw - w) / 2, y: 0, w, h: ch };
    }
    return { x: 0, y: 0, w: cw, h: ch };
  }

  function drawGuides(media, img, state) {
    let layer = media.querySelector(":scope > .ui-rev-layer");
    if (!state.safe && !state.aspect) {
      layer?.remove();
      return;
    }
    const r = imageRect(media, img);
    if (!r.w || !r.h) return;
    if (!layer) {
      layer = el("div", "ui-rev-layer");
      layer.setAttribute("aria-hidden", "true");
      media.append(layer);
    }
    layer.style.left = r.x + "px";
    layer.style.top = r.y + "px";
    layer.style.width = r.w + "px";
    layer.style.height = r.h + "px";
    layer.replaceChildren();

    if (state.safe) {
      const action = el("div", "ui-rev-guide ui-rev-safe-action");
      action.append(el("span", null, "95% action"));
      const title = el("div", "ui-rev-guide ui-rev-safe-title");
      title.append(el("span", null, "90% title"));
      layer.append(action, title);
    }
    if (state.aspect) {
      const ratios = [
        ["16:9", 16 / 9],
        ["16:10", 16 / 10],
        ["21:9", 21 / 9],
      ];
      for (const [label, ratio] of ratios) {
        const current = r.w / r.h;
        const w = current > ratio ? r.h * ratio : r.w;
        const h = current > ratio ? r.h : r.w / ratio;
        const box = el("div", "ui-rev-guide ui-rev-aspect");
        box.dataset.aspect = label;
        box.style.left = (r.w - w) / 2 + "px";
        box.style.top = (r.h - h) / 2 + "px";
        box.style.width = w + "px";
        box.style.height = h + "px";
        box.append(el("span", null, label));
        layer.append(box);
      }
    }
  }

  window.addUIReview = function addUIReview(card, p) {
    if (!card || !p || card.dataset.uiReviewInit) return;
    const imageOpts = (p.options || []).filter(o => o.kind === "image");
    if (!imageOpts.length) return;
    card.dataset.uiReviewInit = "1";
    ensureAssets();

    const targets = [];
    for (const o of imageOpts) {
      const optEl = [...card.querySelectorAll(".opt")].find(x => x.dataset.id === String(o.id));
      const media = optEl?.querySelector(".media");
      const img = media?.querySelector("img");
      if (media && img) {
        media.classList.add("ui-rev-host");
        targets.push({ media, img });
      }
    }
    if (!targets.length) return;

    const state = { safe: false, aspect: false, gray: false, cb: false };
    const sync = () => {
      for (const { media, img } of targets) {
        media.classList.toggle("ui-rev-gray", state.gray);
        media.classList.toggle("ui-rev-cb", state.cb);
        drawGuides(media, img, state);
      }
    };

    const ro = typeof ResizeObserver === "function" ? new ResizeObserver(sync) : null;
    for (const { media, img } of targets) {
      img.addEventListener("load", sync);
      ro?.observe(media);
    }

    let tools = card.querySelector(".pitch-tools");
    if (!tools) {
      tools = el("div", "pitch-tools");
      const opts = card.querySelector(".opts");
      if (opts) opts.before(tools);
      else card.append(tools);
    }

    const bar = el("div", "ui-rev-bar");
    const autoOpen = Boolean(p.ui_review);
    bar.hidden = !autoOpen;

    const toggle = el("button", "ui-rev-toggle", "UI overlays");
    toggle.type = "button";
    toggle.setAttribute("aria-expanded", String(autoOpen));
    if (looksLikeUI(p) && !autoOpen) toggle.title = "UI/HUD review guides & contrast checks";
    toggle.onclick = () => {
      bar.hidden = !bar.hidden;
      toggle.setAttribute("aria-expanded", String(!bar.hidden));
    };

    const controls = [
      ["safe", "Safe area (5% / 10%)"],
      ["aspect", "Aspect guides"],
      ["gray", "Grayscale"],
      ["cb", "Colorblind"],
    ];
    for (const [key, label] of controls) {
      const pill = el("label", "ui-rev-pill");
      const input = el("input");
      input.type = "checkbox";
      input.onchange = () => {
        state[key] = input.checked;
        sync();
      };
      pill.append(input, label);
      bar.append(pill);
    }

    tools.append(toggle);
    tools.after(bar);
  };
})();

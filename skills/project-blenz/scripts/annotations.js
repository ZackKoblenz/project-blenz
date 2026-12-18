(() => {
  const STYLE_ID = "blenz-annotations-style";
  if (!document.getElementById(STYLE_ID)) {
    const style = document.createElement("style");
    style.id = STYLE_ID;
    style.textContent = `
      .pitch-tools { display:flex; align-items:center; gap:8px; flex-wrap:wrap; margin-top:12px; }
      .ann-toggle { background:var(--tile); border:1px solid var(--rule); border-radius:9px; padding:6px 12px; min-height:36px; cursor:pointer; font-size:14px; }
      .ann-toggle:hover { border-color:var(--mist); }
      .ann-toggle[aria-pressed="true"] { background:var(--marigold); color:var(--ink); border-color:var(--marigold); font-weight:700; }
      .ann-media { position:relative; }
      .ann-active .ann-media { cursor:crosshair; }
      .ann-active .ann-media img { user-select:none; -webkit-user-drag:none; }
      .ann-pin { position:absolute; transform:translate(-50%,-50%); width:24px; height:24px; padding:0; border-radius:50%;
        background:var(--marigold); color:var(--ink); border:2px solid var(--ink);
        box-shadow:0 0 0 1.5px rgba(255,255,255,.55), 0 2px 6px rgba(0,0,0,.6);
        font-size:12px; font-weight:700; line-height:1; display:grid; place-items:center; cursor:pointer; z-index:2; }
      .ann-pin.ann-sel { outline:2px solid var(--paper); outline-offset:1px; }
      .ann-pin[data-readonly="true"] { cursor:default; }
      .ann-editor { display:flex; align-items:center; gap:6px; padding:8px 10px; background:var(--deck);
        border-top:1px solid var(--rule); border-bottom:1px solid var(--rule); cursor:default; }
      .ann-editor input { flex:1; min-width:0; background:var(--ink); border:1px solid var(--rule); border-radius:8px; padding:6px 9px; font-size:13px; color:var(--paper); }
      .ann-editor input::placeholder { color:var(--mist); }
      .ann-btn { background:var(--tile); border:1px solid var(--rule); border-radius:8px; padding:5px 10px; font-size:13px; cursor:pointer; flex:none; }
      .ann-btn:hover { border-color:var(--mist); }
      .ann-btn.ann-save { background:var(--marigold); color:var(--ink); border-color:var(--marigold); font-weight:700; }
      .ann-del { background:transparent; border:1px solid var(--rule); border-radius:7px; padding:2px 8px; font-size:13px; color:var(--mist); cursor:pointer; flex:none; }
      .ann-del:hover { color:var(--coral); border-color:var(--coral); }
      .ann-num { width:20px; height:20px; border-radius:50%; background:var(--marigold); color:var(--ink); border:1.5px solid var(--ink);
        font-size:11px; font-weight:700; display:grid; place-items:center; flex:none; }
      .ann-list { margin-top:10px; display:flex; flex-direction:column; gap:6px; }
      .ann-list:empty { display:none; }
      .ann-item { display:flex; align-items:center; gap:8px; padding:6px 10px; background:var(--tile);
        border:1px solid var(--rule); border-radius:9px; font-size:13px; }
      .ann-item.ann-editable { cursor:pointer; }
      .ann-item.ann-editable:hover { border-color:var(--mist); }
      .ann-opt { color:var(--mist); font-weight:700; flex:none; }
      .ann-text { flex:1; min-width:0; color:var(--paper); overflow-wrap:anywhere; }
      .ann-text.ann-empty { color:var(--mist); font-style:italic; }
    `;
    document.head.append(style);
  }

  const round3 = n => Math.round(Math.min(1, Math.max(0, n)) * 1000) / 1000;

  window.addAnnotations = function addAnnotations(card, p) {
    const optEls = [...card.querySelectorAll(".opt")].filter(o => o.dataset.id && o.querySelector("img"));
    if (!optEls.length) return () => [];

    const byId = new Map();
    for (const opt of optEls) {
      const img = opt.querySelector("img");
      const media = img.closest(".media") || img.parentElement;
      media.classList.add("ann-media");
      const labelEl = opt.querySelector(".label");
      const domLabel = labelEl?.childNodes[0]?.textContent?.trim();
      const optMeta = p?.options?.find(o => o.id === opt.dataset.id);
      byId.set(opt.dataset.id, { opt, img, media, label: domLabel || optMeta?.label || opt.dataset.id });
    }

    let items = [];
    let annotating = false;
    let locked = !!p?.decision;
    let activeIdx = -1;
    let toggleBtn = null;
    let editorEl = null;
    const listEl = el("div", "ann-list");

    const stop = e => e.stopPropagation();

    function closeEditor() {
      if (editorEl) { editorEl.remove(); editorEl = null; }
      activeIdx = -1;
    }

    function openEditor(idx) {
      closeEditor();
      if (locked || idx < 0 || idx >= items.length) return;
      const item = items[idx];
      const entry = byId.get(item.option_id);
      if (!entry) return;
      activeIdx = idx;

      const box = el("div", "ann-editor");
      box.addEventListener("click", stop);
      box.addEventListener("keydown", stop);

      const badge = el("span", "ann-num", String(idx + 1));
      const input = el("input");
      input.type = "text";
      input.value = item.text;
      input.placeholder = `Note for pin #${idx + 1}…`;
      input.setAttribute("aria-label", input.placeholder);

      const save = el("button", "ann-btn ann-save", "Done");
      save.type = "button";
      const del = el("button", "ann-del", "Delete");
      del.type = "button";

      input.addEventListener("input", () => {
        item.text = input.value;
        renderList();
        renderPins();
      });
      input.addEventListener("keydown", e => {
        if (e.key === "Enter") {
          e.preventDefault();
          item.text = input.value.trim();
          closeEditor();
          render();
        } else if (e.key === "Escape") {
          e.preventDefault();
          if (!input.value.trim()) {
            const cur = items.indexOf(item);
            if (cur !== -1) items.splice(cur, 1);
          }
          closeEditor();
          render();
        }
      });
      save.onclick = () => {
        item.text = input.value.trim();
        closeEditor();
        render();
      };
      del.onclick = () => {
        const cur = items.indexOf(item);
        if (cur !== -1) items.splice(cur, 1);
        closeEditor();
        render();
      };

      box.append(badge, input, save, del);
      entry.media.after(box);
      editorEl = box;
      renderPins();
      input.focus();
    }

    function renderPins() {
      for (const { media } of byId.values()) {
        media.querySelectorAll(".ann-pin").forEach(n => n.remove());
      }
      items.forEach((item, idx) => {
        const entry = byId.get(item.option_id);
        if (!entry) return;
        const pin = el("button", "ann-pin" + (idx === activeIdx ? " ann-sel" : ""), String(idx + 1));
        pin.type = "button";
        pin.style.left = (item.x * 100) + "%";
        pin.style.top = (item.y * 100) + "%";
        const note = item.text.trim();
        pin.title = note ? `#${idx + 1}: ${note}` : `Pin #${idx + 1}`;
        pin.setAttribute("aria-label", pin.title);
        if (locked) {
          pin.dataset.readonly = "true";
          pin.addEventListener("click", stop);
        } else {
          pin.addEventListener("click", e => {
            e.stopPropagation();
            openEditor(idx);
          });
        }
        entry.media.append(pin);
      });
    }

    function renderList() {
      listEl.replaceChildren();
      items.forEach((item, idx) => {
        const note = item.text.trim();
        if (locked && !note) return;
        const entry = byId.get(item.option_id);
        const row = el("div", "ann-item" + (locked ? "" : " ann-editable"));
        row.append(
          el("span", "ann-num", String(idx + 1)),
          el("span", "ann-opt", (entry?.label || item.option_id) + ":"),
          el("span", "ann-text" + (note ? "" : " ann-empty"), note || "(no note)")
        );
        if (!locked) {
          row.onclick = () => openEditor(idx);
          const del = el("button", "ann-del", "×");
          del.type = "button";
          del.setAttribute("aria-label", `Delete annotation #${idx + 1}`);
          del.onclick = e => {
            e.stopPropagation();
            closeEditor();
            items.splice(idx, 1);
            render();
          };
          row.append(del);
        }
        listEl.append(row);
      });
    }

    function render() {
      renderPins();
      renderList();
    }

    function placeList() {
      const verdict = card.querySelector(".verdict");
      if (locked && verdict) {
        verdict.after(listEl);
      } else if (!listEl.isConnected) {
        const opts = card.querySelector(".opts");
        if (opts) opts.after(listEl);
        else card.append(listEl);
      }
    }

    function lockWith(decision) {
      locked = true;
      annotating = false;
      card.classList.remove("ann-active");
      closeEditor();
      if (toggleBtn) { toggleBtn.remove(); toggleBtn = null; }
      const saved = Array.isArray(decision?.annotations) ? decision.annotations : [];
      items = saved
        .filter(a => a && byId.has(a.option_id) && typeof a.x === "number" && typeof a.y === "number")
        .map(a => ({ option_id: a.option_id, x: round3(a.x), y: round3(a.y), text: String(a.text || "").trim() }));
      placeList();
      render();
    }

    if (!locked) {
      let tools = card.querySelector(".pitch-tools");
      if (!tools) {
        tools = el("div", "pitch-tools");
        const opts = card.querySelector(".opts");
        if (opts) opts.before(tools);
        else card.append(tools);
      }
      toggleBtn = el("button", "ann-toggle", "Annotate");
      toggleBtn.type = "button";
      toggleBtn.setAttribute("aria-pressed", "false");
      toggleBtn.onclick = () => {
        if (locked) return;
        annotating = !annotating;
        toggleBtn.setAttribute("aria-pressed", String(annotating));
        card.classList.toggle("ann-active", annotating);
        if (!annotating) closeEditor();
      };
      tools.append(toggleBtn);

      for (const [optId, { media }] of byId.entries()) {
        media.addEventListener("click", e => {
          if (locked || !annotating) return;
          if (e.target.closest(".ann-pin")) return;
          e.stopPropagation();
          e.preventDefault();
          const rect = media.getBoundingClientRect();
          if (!rect.width || !rect.height) return;
          const x = round3((e.clientX - rect.left) / rect.width);
          const y = round3((e.clientY - rect.top) / rect.height);
          items.push({ option_id: optId, x, y, text: "" });
          render();
          openEditor(items.length - 1);
        });
      }
      placeList();
    } else {
      lockWith(p.decision);
    }

    card.addEventListener("blenz:decided", e => {
      const detail = e.detail?.decision || e.detail;
      lockWith(detail);
    });

    return () => items
      .map(a => ({ option_id: a.option_id, x: a.x, y: a.y, text: a.text.trim() }))
      .filter(a => a.text.length > 0);
  };
})();

(() => {
  const style = document.createElement("style");
  style.textContent = `
    .compare-open, .compare-view button { background:var(--tile); border:1px solid var(--rule); border-radius:9px; padding:8px 14px; min-height:44px; cursor:pointer; }
    .compare-open { margin:12px 8px 0 0; }
    .compare-view { background:var(--ink); color:var(--paper); border:0; width:100%; height:100%; max-width:none; max-height:none;
      padding:max(14px,env(safe-area-inset-top)) max(16px,env(safe-area-inset-right)) max(14px,env(safe-area-inset-bottom)) max(16px,env(safe-area-inset-left)); }
    .compare-view[open] { display:flex; flex-direction:column; gap:14px; }
    body:has(.compare-view[open]) { overflow:hidden; }
    .compare-view h2 { margin:0; font-size:20px; overflow-wrap:anywhere; }
    .compare-view button:hover, .compare-open:hover { border-color:var(--mist); }
    .compare-view button[aria-pressed=true] { background:var(--marigold); color:var(--ink); }
    .compare-view button:disabled { opacity:.6; cursor:default; }
    .compare-bar, .compare-pair, .compare-models { display:flex; gap:10px; align-items:center; justify-content:space-between; }
    .compare-pair label { display:flex; align-items:center; gap:8px; flex:1; min-width:0; font-weight:700; }
    .compare-pair select { flex:1; min-width:0; max-width:none; min-height:44px; }
    .compare-stage { flex:1; position:relative; min-height:170px; background:var(--deck); border-radius:12px; overflow:hidden; }
    .compare-view input { accent-color:var(--marigold); height:44px; margin:0; cursor:pointer; }
    .compare-wipe img { position:absolute; inset:0; width:100%; height:100%; object-fit:contain; }
    .compare-wipe img:first-child { clip-path:inset(0 calc(100% - var(--split)) 0 0); }
    .compare-wipe img:nth-child(2) { clip-path:inset(0 0 0 var(--split)); }
    .compare-wipe::after { content:""; position:absolute; inset:0 auto 0 var(--split); width:2px; transform:translateX(-50%); background:var(--marigold); }
    .compare-wipe { touch-action:none; cursor:ew-resize; }
    .compare-models .media { flex:1; min-width:0; height:100%; margin:0; }
    .compare-models .media model-viewer { height:100%; }
    .compare-audio { display:flex; flex-direction:column; gap:18px; justify-content:center; align-items:center; padding:16px; }
    .compare-audio .compare-bar { width:min(100%,640px); flex-wrap:wrap; justify-content:center; }
    .compare-audio input { flex:1; min-width:80px; }
    .compare-audio output { font-variant-numeric:tabular-nums; }
    @media(max-width:550px) { .compare-pair label { flex-direction:column; align-items:stretch; gap:4px; } }
  `;
  document.head.append(style);

  function images(stage, pair, src, error) {
    stage.classList.add("compare-wipe");
    for (const option of pair) {
      const img = el("img");
      img.alt = option.label;
      img.onerror = error;
      img.src = src(option);
      stage.append(img);
    }
    const split = el("input");
    split.type = "range";
    split.setAttribute("aria-label", "Image divider, percentage of A visible");
    split.oninput = () => stage.style.setProperty("--split", split.value + "%");
    split.oninput();
    stage.onpointerdown = e => {
      stage.setPointerCapture(e.pointerId);
      stage.onpointermove(e);
    };
    stage.onpointermove = e => {
      if (!stage.hasPointerCapture(e.pointerId)) return;
      const rect = stage.getBoundingClientRect();
      split.value = 100 * (e.clientX - rect.left) / rect.width;
      split.oninput();
    };
    stage.after(split);
  }

  function models(stage, pair, src, error) {
    stage.classList.add("compare-models");
    const viewers = pair.map(option => {
      const media = mediaFor("model", src(option), option.name);
      const viewer = media.querySelector("model-viewer");
      viewer.removeAttribute("auto-rotate");
      viewer.setAttribute("disable-pan", "");
      viewer.setAttribute("interaction-prompt", "none");
      viewer.alt = option.label;
      viewer.addEventListener("error", error);
      stage.append(media);
      return viewer;
    });
    // Scale orbit distance to each model's framing instead of assuming identical units.
    const base = [];
    viewers.forEach((viewer, i) => {
      viewer.addEventListener("load", () => { base[i] = viewer.getCameraOrbit().radius; });
      viewer.addEventListener("camera-change", e => {
        if (e.detail.source !== "user-interaction" || !base[0] || !base[1]) return;
        const other = viewers[1 - i], orbit = viewer.getCameraOrbit();
        other.cameraOrbit = orbit.theta + "rad " + orbit.phi + "rad " + (orbit.radius * base[1-i] / base[i]) + "m";
        other.fieldOfView = viewer.getFieldOfView() + "deg";
        other.jumpCameraToGoal();
      });
    });
    loadScript("https://cdn.jsdelivr.net/npm/@google/model-viewer@4/dist/model-viewer.min.js", true).catch(error);
  }

  function audio(stage, pair, src, error) {
    stage.classList.add("compare-audio");
    const context = new AudioContext(), request = new AbortController();
    const buttons = el("div", "compare-bar"), controls = el("div", "compare-bar");
    const play = el("button", null, "Loading…"), seek = el("input"), time = el("output");
    seek.type = "range";
    seek.step = "0.01";
    seek.value = 0;
    seek.setAttribute("aria-label", "Playback position in seconds");
    seek.disabled = play.disabled = true;
    controls.append(play, seek, time);
    stage.append(buttons, controls);
    const gains = pair.map(() => {
      const gain = context.createGain();
      gain.connect(context.destination);
      return gain;
    });
    function listen(index) {
      gains.forEach((gain, i) => {
        gain.gain.value = i === index ? 1 : 0;
        buttons.children[i].setAttribute("aria-pressed", String(i === index));
      });
    }
    pair.forEach((option, i) => {
      const button = el("button", null, "Listen to " + (i ? "B" : "A"));
      button.onclick = () => listen(i);
      buttons.append(button);
    });
    listen(0);
    let buffers, sources = [], start, frame;
    function stop() {
      cancelAnimationFrame(frame);
      sources.forEach(source => source.stop());
      sources = [];
      play.textContent = "Play";
    }
    function update() {
      if (sources.length) seek.value = context.currentTime - start;
      time.textContent = Number(seek.value).toFixed(2) + " / " + Number(seek.max).toFixed(2) + " s";
      if (Number(seek.value) >= Number(seek.max)) stop();
      if (sources.length) frame = requestAnimationFrame(update);
    }
    function begin() {
      const offset = Number(seek.value), when = context.currentTime + 0.02;
      start = when - offset;
      buffers.forEach((buffer, i) => {
        if (offset >= buffer.duration) return;
        const source = context.createBufferSource();
        source.buffer = buffer;
        source.connect(gains[i]);
        source.start(when, offset);
        sources.push(source);
      });
      play.textContent = "Pause";
      update();
    }
    play.onclick = () => {
      if (sources.length) return stop();
      if (Number(seek.value) >= Number(seek.max)) seek.value = 0;
      context.resume().catch(error);
      begin();
    };
    seek.oninput = () => {
      if (sources.length) { stop(); begin(); } else update();
    };
    Promise.all(pair.map(async option => {
      const r = await fetch(src(option), { signal:request.signal });
      if (!r.ok) throw new Error(r.status);
      return context.decodeAudioData(await r.arrayBuffer());
    })).then(data => {
      buffers = data;
      seek.max = Math.max(...buffers.map(b => b.duration)).toFixed(2);
      play.textContent = "Play";
      seek.disabled = play.disabled = false;
      update();
    }).catch(() => { if (!request.signal.aborted) error(); });
    return () => { request.abort(); stop(); context.close(); };
  }

  function compare(p, kind, options) {
    document.querySelectorAll("audio,video").forEach(m => m.pause());
    const dialog = el("dialog", "compare-view"), head = el("div", "compare-bar"), pair = el("div", "compare-pair");
    const close = el("button", null, "Close"), content = el("div");
    dialog.setAttribute("aria-label", "Compare " + p.title);
    close.onclick = () => dialog.close();
    head.append(el("h2", null, p.title), close);
    content.style.display = "contents";
    dialog.append(head, pair, content);
    const selects = ["A", "B"].map((letter, i) => {
      const label = el("label", null, letter), sel = el("select");
      options.forEach(o => sel.add(new Option(o.label, o.id)));
      sel.selectedIndex = i;
      label.append(sel);
      pair.append(label);
      return sel;
    });
    const src = o => "/pitchfile/" + encodeURIComponent(p.id) + "/" + encodeURIComponent(o.id);
    let dispose;
    function draw() {
      dispose?.();
      const stage = el("div", "compare-stage"), message = el("div");
      message.setAttribute("role", "status");
      content.replaceChildren(stage, message);
      const chosen = selects.map(s => options[s.selectedIndex]);
      const render = {image:images, model:models, audio}[kind];
      dispose = render(stage, chosen, src, () => { message.textContent = "Preview unavailable. Check both files and your connection."; });
    }
    selects.forEach((s, i) => {
      let last = s.selectedIndex;
      s.onfocus = () => { last = s.selectedIndex; };
      s.onchange = () => {
        if (selects[1-i].selectedIndex === s.selectedIndex) selects[1-i].selectedIndex = last;
        last = s.selectedIndex;
        draw();
      };
    });
    const leave = () => dialog.close();
    window.addEventListener("hashchange", leave);
    dialog.onclose = () => {
      window.removeEventListener("hashchange", leave);
      dispose?.();
      dialog.remove();
    };
    document.body.append(dialog);
    dialog.showModal();
    draw();
  }

  window.addComparison = (card, p) => {
    for (const [kind, label] of [["image", "images"], ["model", "3D models"], ["audio", "audio"]]) {
      const options = p.options.filter(o => o.kind === kind && (kind !== "model" || /\.(glb|gltf)$/i.test(o.name)))
        .map((o, i) => p.blind ? {...o, label:"Option " + (i + 1)} : o);
      if (options.length < 2) continue;
      const open = el("button", "compare-open", "Compare " + label);
      open.type = "button";
      open.onclick = () => compare(p, kind, options);
      card.append(open);
    }
  };
})();
